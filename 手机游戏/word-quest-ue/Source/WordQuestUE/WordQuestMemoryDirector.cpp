#include "WordQuestMemoryDirector.h"
#include "Misc/ConfigCacheIni.h"
#include "WordQuestTextbookSession.h"
#include "UObject/UObjectIterator.h"
#include "WordQuestFirstPersonCharacter.h"
#include "WordQuestNpcDirector.h"
#include "WordQuestExerciseWidget.h"
#include "WordQuestMemoryFragment.h"
#include "Blueprint/UserWidget.h"
#include "Framework/Application/SlateApplication.h"
#include "WordQuestRenderDiagnostics.h"
#include "Components/WidgetComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/GameInstance.h"
#include "Engine/EngineTypes.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerInput.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "UnrealClient.h"
#include "Sound/SoundWaveProcedural.h"
#include "InputCoreTypes.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Misc/App.h"
#include "HAL/FileManager.h"
#include "Serialization/JsonSerializer.h"
#include "Kismet/GameplayStatics.h"
#include "EngineUtils.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/PointLight.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/MeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Camera/CameraActor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "UnrealClient.h"

namespace {

TSharedPtr<FJsonObject> ReadJson(const FString& Relative)
{
 FString Text; TSharedPtr<FJsonObject> Result;
 if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/Relative)))
  FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Result);
 return Result;
}
FString Field(TSharedPtr<FJsonObject> Object,const FString& Key)
{
 FString Value; if(Object) Object->TryGetStringField(Key,Value); return Value;
}
bool IsNumberArray(const TArray<TSharedPtr<FJsonValue>>* Values,int32 Count)
{
 if(!Values||Values->Num()<Count)return false;
 for(int32 Index=0;Index<Count;Index++)
  if(!(*Values)[Index].IsValid()||(*Values)[Index]->Type!=EJson::Number||!FMath::IsFinite((*Values)[Index]->AsNumber()))return false;
 return true;
}
void SplitSentences(const FString& Paragraph,TArray<FString>& Out)
{
 FString Current;
 for(int32 Index=0;Index<Paragraph.Len();Index++)
 {
  const TCHAR C=Paragraph[Index]; Current.AppendChar(C);
  if((C=='.'||C=='?'||C=='!')&&(Index+1==Paragraph.Len()||FChar::IsWhitespace(Paragraph[Index+1])))
  { if(!Current.TrimStartAndEnd().IsEmpty())Out.Add(Current.TrimStartAndEnd());Current.Reset(); }
 }
 if(!Current.TrimStartAndEnd().IsEmpty())Out.Add(Current.TrimStartAndEnd());
}
}
UWordQuestMemoryDirector::UWordQuestMemoryDirector()
{
 PrimaryComponentTick.bCanEverTick=true;
 PrimaryComponentTick.bTickEvenWhenPaused=true;
}
void UWordQuestMemoryDirector::BeginPlay()
{
 Super::BeginPlay();auto* PC=UGameplayStatics::GetPlayerController(this,0);if(!PC)return;
 UI=CreateWidget<UWordQuestExerciseWidget>(PC);UI->Setup(this);UI->AddToViewport(50);
 PC->SetTickableWhenPaused(true);
 SetLearningInputMode(false);
 Grade=GetWorld()->SpawnActor<APostProcessVolume>();Grade->bUnbound=true;Grade->Priority=100;
 if(GEngine) GEngine->OnTravelFailure().AddUObject(this,&UWordQuestMemoryDirector::HandleTravelFailure);
 if(!LoadArticle()){SetMessage(Error);return;}
 // Asset completeness belongs to the delivery checker. It must remain FAIL in
 // reports without replacing a playable article with an opaque preparation screen.
 int32 UnfinishedAssets=0;
 for(TActorIterator<AActor> It(GetWorld());It;++It)
  if(It->ActorHasTag(TEXT("needs_final_asset")))++UnfinishedAssets;
 if(UnfinishedAssets>0)
  UE_LOG(LogTemp,Warning,TEXT("WQ_VISUAL_QUALITY_FAIL 画面质量检查未通过：仍缺少 %d 项最终资源"),UnfinishedAssets);
 IndexSceneActors();
 // Preview the authored scene in a separate session without changing the book or its bookmarks.
 if(FPlatformMisc::GetEnvironmentVariable(TEXT("WQ_TEXTBOOK_ENGINE_QA"))==TEXT("1"))
 {
  const FString Preview=FPlatformMisc::GetEnvironmentVariable(TEXT("RW3_PREVIEW_SCENE"));
  if(!Preview.IsEmpty())
   for(int32 Index=0;Index<Scenes.Num();++Index)
    if(Field(Scenes[Index]->AsObject(),TEXT("id"))==Preview)
    {
     SceneIndex=Index;
     break;
    }
 }
 EnterScene();
 if(!Error.IsEmpty()) ReportSceneEntryFailure();
}
void UWordQuestMemoryDirector::EndPlay(const EEndPlayReason::Type Reason)
{
 Narration.Stop();
 if(GEngine) GEngine->OnTravelFailure().RemoveAll(this);
 UGameplayStatics::SetGamePaused(this,false);ClearWordFocus();ClearWorldFragments(false);for(auto A:FadingFragments)if(A)A->Destroy();for(auto A:MemoryDust)if(A)A->Destroy();if(TransitionFragment)TransitionFragment->Destroy();if(Scanline)Scanline->Destroy();if(ViewCamera){ViewCamera->Destroy();ViewCamera=nullptr;}if(UI)UI->RemoveFromParent();Super::EndPlay(Reason);
}
bool UWordQuestMemoryDirector::LoadArticle()
{
 const auto Route=FWordQuestArticleRoute::FromWorld(this);
 if(!Route.IsSet())
 {
  Error=TEXT("This level is not a textbook article.");
  return false;
 }
 ArticleRoute=Route.GetValue();
 Unit=ArticleRoute.GetUnit();
 Section=ArticleRoute.GetSectionKey();
 auto Data=ReadJson(FString::Printf(TEXT("Data/memory/textbook_scenes/unit%02d.json"),Unit));
 const TArray<TSharedPtr<FJsonValue>>* Articles=nullptr;
 if(!Data||!Data->TryGetArrayField(TEXT("articles"),Articles)){Error=TEXT("Article scene data is unavailable.");return false;}
 for(auto Value:*Articles)
 {
  auto Article=Value->AsObject();
  if(Field(Article,TEXT("section"))!=Section) continue;
  const TArray<TSharedPtr<FJsonValue>>* SectionScenes=nullptr;
  if(Article->TryGetArrayField(TEXT("scenes"),SectionScenes)) Scenes=*SectionScenes;
  break;
 }
 auto ArticleBook=ReadJson(FString::Printf(TEXT("Data/textbook/rw3/articles/unit%02d.json"),Unit));
 const TArray<TSharedPtr<FJsonValue>>* Texts=nullptr;
 bool bFoundArticleText=false;
 if(ArticleBook&&ArticleBook->TryGetArrayField(TEXT("texts"),Texts))for(auto Value:*Texts)
 {
  auto Text=Value->AsObject();
  if(Field(Text,TEXT("section"))!=Section)continue;
  const TArray<TSharedPtr<FJsonValue>>* SourceParagraphs=nullptr;
  if(!Text->TryGetArrayField(TEXT("paragraphs"),SourceParagraphs))break;
  for(const auto& Paragraph:*SourceParagraphs)
  {
   if(Paragraph->Type!=EJson::String){Paragraphs.Reset();break;}
   Paragraphs.Add(Paragraph->AsString());
  }
  bFoundArticleText=!Paragraphs.IsEmpty();
  break;
 }
 auto Book=ReadJson(TEXT("Data/content/textbook_units.json"));
 const TArray<TSharedPtr<FJsonValue>>* BookUnits=nullptr;
 if(Book&&Book->TryGetArrayField(TEXT("units"),BookUnits))for(auto Value:*BookUnits)
 {
  auto Candidate=Value->AsObject();
  if(Field(Candidate,TEXT("unit_id"))==FString::Printf(TEXT("unit%02d"),Unit)){UnitData=Candidate;break;}
 }
 if(!bFoundArticleText||!UnitData||Scenes.IsEmpty())
 {Error=TEXT("Textbook paragraphs or scene mapping are missing.");return false;}
 const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
 if(UnitData->TryGetArrayField(TEXT("vocabulary"),Values))for(auto Value:*Values)
 {auto Word=Value->AsObject();const FString Key=Field(Word,TEXT("word")).ToLower();Meanings.Add(Key,Field(Word,TEXT("meaning_cn")));Phonetics.Add(Key,Field(Word,TEXT("phonetic")));}
 auto Questions=ReadJson(FString::Printf(TEXT("Data/textbook/rw3/exercises/unit%02d.json"),Unit));Values=nullptr;
 if(Questions&&Questions->TryGetArrayField(TEXT("exercises"),Values))Exercises=*Values;
 return !Paragraphs.IsEmpty();
}
void UWordQuestMemoryDirector::IndexSceneActors()
{
 ActorsBySet.Reset();
 AuthoredActorCollision.Reset();
 for(TActorIterator<AActor> It(GetWorld());It;++It)
 {
  AActor* Actor=*It;
  for(const FName Tag:Actor->Tags)
  {
   if(!Tag.ToString().StartsWith(TEXT("set:"))) continue;
   ActorsBySet.FindOrAdd(Tag).AddUnique(Actor);
   AuthoredActorCollision.FindOrAdd(Actor)=Actor->GetActorEnableCollision();
  }
 }
}
void UWordQuestMemoryDirector::ActivateSceneSet(FName Set)
{
 ActiveSet=Set;
 for(const auto& Entry:AuthoredActorCollision)
 {
  AActor* Actor=Entry.Key.Get();
  if(!Actor) continue;
  // Text C is played as the narrator; its third-person stand-in overlaps the player route.
  const bool bPlayerStandIn=Section==TEXT("section_c")&&Actor->ActorHasTag(TEXT("actor:me"));
  const bool bActive=Actor->ActorHasTag(ActiveSet)&&!bPlayerStandIn;
  const bool bSolid=Entry.Value&&!Actor->ActorHasTag(TEXT("environment:sky"))&&!Actor->ActorHasTag(TEXT("environment:fog"));
  Actor->SetActorHiddenInGame(!bActive);
  Actor->SetActorEnableCollision(bActive&&bSolid);
  if(auto* Root=Actor->GetRootComponent()) Root->SetVisibility(bActive,true);
  if(auto* PP=Cast<APostProcessVolume>(Actor))
  {
   PP->bEnabled=bActive;
   if(bActive&&Actor->ActorHasTag(TEXT("environment:ppv"))) UWordQuestRenderDiagnostics::ConfigureAdaptiveExposure(PP);
  }
 }
}
void UWordQuestMemoryDirector::EnterScene()
{
 if(!Scenes.IsValidIndex(SceneIndex))
 {
  CompleteArticle();
  return;
 }
 const auto Scene=Scenes[SceneIndex]->AsObject();
 const FString Id=Field(Scene,TEXT("id"));
 const TArray<TSharedPtr<FJsonValue>>* OriginValues=nullptr;
 const TArray<TSharedPtr<FJsonValue>>* ParagraphValues=nullptr;
 if(!Scene||Id.IsEmpty()||!Scene->TryGetArrayField(TEXT("origin"),OriginValues)
    ||!IsNumberArray(OriginValues,3)||!Scene->TryGetArrayField(TEXT("paragraphs"),ParagraphValues))
 {
  Error=TEXT("Scene identity, origin or paragraph data is invalid.");
  return;
 }
 double ExposureBias = 0.;
 const TSharedPtr<FJsonObject>* Light = nullptr;
 if (Scene->TryGetObjectField(TEXT("light"), Light))
 {
  const auto Bias = (*Light)->TryGetField(TEXT("play_exposure_bias"));
  if (Bias && (Bias->Type != EJson::Number || !Bias->TryGetNumber(ExposureBias) ||
               !FMath::IsFinite(ExposureBias) || ExposureBias < -3. || ExposureBias > 3.))
  {
   Error = FString::Printf(TEXT("场景 %s 的第一人称曝光补偿无效。"), *Id);
   return;
  }
 }
 const FVector Origin=FVector((*OriginValues)[0]->AsNumber(),(*OriginValues)[1]->AsNumber(),(*OriginValues)[2]->AsNumber())*100.0;
 TArray<FString> SceneSentences, SceneExercises;
 TArray<int32> SceneParagraphs, SceneVoiceIndices;
 const TSharedPtr<FJsonObject>* SentenceRanges=nullptr;
 Scene->TryGetObjectField(TEXT("paragraph_sentences"),SentenceRanges);
 for(const auto& Value:*ParagraphValues)
 {
  const double Number=Value.IsValid()&&Value->Type==EJson::Number?Value->AsNumber():0.0;
  if(!FMath::IsFinite(Number)||Number<1.0||Number>Paragraphs.Num()||FMath::FloorToDouble(Number)!=Number)
  {
   Error=FString::Printf(TEXT("Invalid textbook paragraph reference in %s."),*Id);
    return;
  }
  const int32 Index=static_cast<int32>(Number)-1;
  const int32 ParagraphNumber=Index+1;
  TArray<FString> UnvoicedSentences;
  const FWordQuestNarratedParagraph* Spoken=NarratedParagraphs.Find(ParagraphNumber);
  if(!Spoken&&Unit==1)
  {
   FWordQuestNarratedParagraph NewParagraph;
   if(NewParagraph.Load(Unit,Section,ParagraphNumber,Paragraphs[Index]))
    Spoken=&NarratedParagraphs.Add(ParagraphNumber,MoveTemp(NewParagraph));
   else
    UE_LOG(LogTemp,Error,TEXT("旁白时间轴缺失或原文不匹配：单元 %d，%s，第 %d 段"),Unit,*Section,ParagraphNumber);
  }
  if(!Spoken) SplitSentences(Paragraphs[Index],UnvoicedSentences);
  const TArray<FString>& Beats=Spoken?Spoken->Sentences:UnvoicedSentences;
  int32 From=1, To=Beats.Num();
  const TArray<TSharedPtr<FJsonValue>>* Range=nullptr;
  if(SentenceRanges&&(*SentenceRanges)->TryGetArrayField(FString::FromInt(ParagraphNumber),Range))
  {
   if(!IsNumberArray(Range,2)||(*Range)[0]->AsNumber()<1||(*Range)[1]->AsNumber()>Beats.Num()||
      (*Range)[0]->AsNumber()!=FMath::FloorToDouble((*Range)[0]->AsNumber())||
      (*Range)[1]->AsNumber()!=FMath::FloorToDouble((*Range)[1]->AsNumber())||
      (*Range)[0]->AsNumber()>(*Range)[1]->AsNumber())
   {
    Error=FString::Printf(TEXT("场景 %s 的课文句子范围无效。"),*Id);
    return;
   }
   From=int32((*Range)[0]->AsNumber());
   To=int32((*Range)[1]->AsNumber());
  }
  for(int32 Sentence=From-1;Sentence<To;++Sentence)
  {
   SceneSentences.Add(Beats[Sentence]);
   SceneParagraphs.Add(ParagraphNumber);
   SceneVoiceIndices.Add(Spoken?Sentence:INDEX_NONE);
  }
 }
 const TArray<TSharedPtr<FJsonValue>>* Refs=nullptr;
 if(Scene->TryGetArrayField(TEXT("exercises"),Refs))for(auto V:*Refs)SceneExercises.Add(V->AsString());
 const TArray<TSharedPtr<FJsonValue>>* Shots=nullptr;
 if(!Scene->TryGetArrayField(TEXT("shots"),Shots)||!Shots||Shots->IsEmpty())
 {Error=FString::Printf(TEXT("Scene %s has no player camera."),*Id);return;}
 int32 PlayerShotIndex=0;
 const bool bPortraitView=FPlatformMisc::GetEnvironmentVariable(TEXT("WQ_TEXTBOOK_ENGINE_QA"))==TEXT("1")
  && FPlatformMisc::GetEnvironmentVariable(TEXT("RW3_PREVIEW_SCENE"))==Id;
 if(bPortraitView && Id==TEXT("u01a_s6") && Shots->Num()>1) PlayerShotIndex=1;
 const bool bHasRoomBounds=Scene->HasField(TEXT("room"));
 FVector2D RoomMin(0,0),RoomMax(0,0);
 const TSharedPtr<FJsonObject>* RoomPtr=nullptr;
 if(bHasRoomBounds)
 {
  if(!Scene->TryGetObjectField(TEXT("room"),RoomPtr)||!RoomPtr||!RoomPtr->IsValid())
  {Error=FString::Printf(TEXT("Room scene %s has invalid player spawn bounds."),*Id);return;}
  const auto Room=*RoomPtr;
  const TArray<TSharedPtr<FJsonValue>>* RoomX=nullptr;const TArray<TSharedPtr<FJsonValue>>* RoomY=nullptr;
  if(!Room->TryGetArrayField(TEXT("x"),RoomX)||!Room->TryGetArrayField(TEXT("y"),RoomY)||
     !IsNumberArray(RoomX,2)||!IsNumberArray(RoomY,2))
  {Error=FString::Printf(TEXT("Room scene %s has invalid player spawn bounds."),*Id);return;}
  const double RoomMinX=(*RoomX)[0]->AsNumber(),RoomMaxX=(*RoomX)[1]->AsNumber();
  const double RoomMinY=(*RoomY)[0]->AsNumber(),RoomMaxY=(*RoomY)[1]->AsNumber();
  if(RoomMinX>=RoomMaxX||RoomMinY>=RoomMaxY)
  {Error=FString::Printf(TEXT("Room scene %s has reversed player spawn bounds."),*Id);return;}
  RoomMin=FVector2D(RoomMinX+.45,RoomMinY+.45);RoomMax=FVector2D(RoomMaxX-.45,RoomMaxY-.45);
  if(RoomMin.X>=RoomMax.X||RoomMin.Y>=RoomMax.Y)
  {Error=FString::Printf(TEXT("Room scene %s has no player capsule clearance after applying the 0.45 m wall margin."),*Id);return;}
  bool bFoundInteriorShot=false;
  for(int32 Index=0;Index<Shots->Num();Index++)
  {
   const auto Candidate=(*Shots)[Index]->AsObject();const TArray<TSharedPtr<FJsonValue>>* CandidatePos=nullptr;
   const TArray<TSharedPtr<FJsonValue>>* CandidateLook=nullptr;
   if(!Candidate||!Candidate->TryGetArrayField(TEXT("pos"),CandidatePos)||!Candidate->TryGetArrayField(TEXT("look"),CandidateLook)||
      !IsNumberArray(CandidatePos,3)||!IsNumberArray(CandidateLook,3))continue;
   const double X=(*CandidatePos)[0]->AsNumber(),Y=(*CandidatePos)[1]->AsNumber();
   if(X>RoomMin.X&&X<RoomMax.X&&Y>RoomMin.Y&&Y<RoomMax.Y){PlayerShotIndex=Index;bFoundInteriorShot=true;break;}
  }
  if(!bFoundInteriorShot)
  {Error=FString::Printf(TEXT("Room scene %s has no camera at least 0.45 m inside its player spawn bounds."),*Id);return;}
 }
 const auto PlayerShot=(*Shots)[PlayerShotIndex]->AsObject();
 if(!PlayerShot){Error=FString::Printf(TEXT("Scene %s has an invalid player camera."),*Id);return;}
 const FString PlayerShotName=Field(PlayerShot,TEXT("name"));
 const TArray<TSharedPtr<FJsonValue>>* PlayerPos=nullptr;const TArray<TSharedPtr<FJsonValue>>* PlayerLook=nullptr;
 if(!PlayerShot->TryGetArrayField(TEXT("pos"),PlayerPos)||!PlayerShot->TryGetArrayField(TEXT("look"),PlayerLook)||
    !IsNumberArray(PlayerPos,3)||!IsNumberArray(PlayerLook,3))
 {Error=FString::Printf(TEXT("Scene %s has an invalid player camera transform."),*Id);return;}
 const FName Set(*(TEXT("set:")+Id));
 if(!ActorsBySet.Contains(Set))
 {
  Error=FString::Printf(TEXT("No built scene actors for %s."),*Id);
  return;
 }
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC)
 {
  Error=FString::Printf(TEXT("Scene %s has no local player controller."),*Id);
  return;
 }
 FString InteractionPrompt, InteractionResult;
 TArray<FName> InteractionKits;
 const TSharedPtr<FJsonObject>* Interaction=nullptr;
 if(Scene->TryGetObjectField(TEXT("interaction"),Interaction))
 {
  const TArray<TSharedPtr<FJsonValue>>* Kits=nullptr;
  InteractionPrompt=Field(*Interaction,TEXT("prompt"));
  InteractionResult=Field(*Interaction,TEXT("result"));
  if((*Interaction)->TryGetArrayField(TEXT("kits"),Kits))
  {
   for(const auto& Kit:*Kits)
   {
    FString KitName;
    if(Kit.IsValid()&&Kit->TryGetString(KitName)&&!KitName.IsEmpty())
     InteractionKits.AddUnique(FName(*(TEXT("kit:")+KitName)));
   }
  }
  const auto& Actors=ActorsBySet.FindChecked(Set);
  if(InteractionPrompt.IsEmpty()||InteractionResult.IsEmpty()||InteractionKits.IsEmpty()||
     !Actors.ContainsByPredicate([&InteractionKits](const TWeakObjectPtr<AActor>& Actor)
     {
      return Actor.IsValid()&&InteractionKits.ContainsByPredicate([&Actor](FName Kit){return Actor->ActorHasTag(Kit);});
     }))
  {
   Error=FString::Printf(TEXT("场景 %s 缺少交互配置或已布置的目标道具。"),*Id);
   return;
  }
 }
 ActivateSceneSet(Set);
 const FVector AuthoredPos=Origin+FVector((*PlayerPos)[0]->AsNumber(),(*PlayerPos)[1]->AsNumber(),(*PlayerPos)[2]->AsNumber())*100.0;
 const FVector Look=Origin+FVector((*PlayerLook)[0]->AsNumber(),(*PlayerLook)[1]->AsNumber(),(*PlayerLook)[2]->AsNumber())*100.0;
 FVector Pos=AuthoredPos;
 if(bHasRoomBounds)
 {
  const auto* DefaultHuman=GetDefault<AWordQuestFirstPersonCharacter>();
  const auto* Capsule=DefaultHuman?DefaultHuman->GetCapsuleComponent():nullptr;
  if(!Capsule){Error=FString::Printf(TEXT("Room scene %s cannot read the player capsule."),*Id);return;}
  const float CapsuleRadius=Capsule->GetScaledCapsuleRadius(),CapsuleHalfHeight=Capsule->GetScaledCapsuleHalfHeight();
  const FCollisionShape SpawnShape=FCollisionShape::MakeCapsule(CapsuleRadius,CapsuleHalfHeight);
  FCollisionQueryParams Query(SCENE_QUERY_STAT(TextbookRoomSpawn),false);
  if(PC->GetPawn())Query.AddIgnoredActor(PC->GetPawn());
  // A capsule resting on its intended room floor is a valid spawn. Ignore only
  // authored floor actors here; furniture and walls must still block the query.
  for(TActorIterator<AActor> It(GetWorld());It;++It)
   if((*It)->ActorHasTag(TEXT("arch:floor")))Query.AddIgnoredActor(*It);
  auto IsBlocked=[&](double X,double Y)
  {
   const FVector CapsuleCenter=Origin+FVector(X*100.0,Y*100.0,CapsuleHalfHeight);
   return GetWorld()->OverlapBlockingTestByChannel(CapsuleCenter,FQuat::Identity,ECC_Pawn,SpawnShape,Query);
  };
  double ChosenX=(*PlayerPos)[0]->AsNumber(),ChosenY=(*PlayerPos)[1]->AsNumber();
  bool bFoundClearSpawn=!IsBlocked(ChosenX,ChosenY);
  for(int32 Ring=1;Ring<=6&&!bFoundClearSpawn;Ring++)
  {
   const double RadiusMeters=Ring*.25;const int32 Samples=Ring*8;
   for(int32 Sample=0;Sample<Samples;Sample++)
   {
    const double Angle=2.0*PI*Sample/Samples;
    const double X=(*PlayerPos)[0]->AsNumber()+FMath::Cos(Angle)*RadiusMeters;
    const double Y=(*PlayerPos)[1]->AsNumber()+FMath::Sin(Angle)*RadiusMeters;
    if(X<=RoomMin.X||X>=RoomMax.X||Y<=RoomMin.Y||Y>=RoomMax.Y||IsBlocked(X,Y))continue;
    ChosenX=X;ChosenY=Y;bFoundClearSpawn=true;break;
   }
  }
  if(!bFoundClearSpawn)
  {Error=FString::Printf(TEXT("Room scene %s has no collision-free player spawn within 1.5 m of its authored camera."),*Id);return;}
  Pos.X=Origin.X+ChosenX*100.0;Pos.Y=Origin.Y+ChosenY*100.0;
 }
 const FRotator Rot=(Look-Pos).Rotation();
 auto* Human=Cast<AWordQuestFirstPersonCharacter>(PC->GetPawn());
 if(!Human)
 {
  const auto* Capsule=GetDefault<AWordQuestFirstPersonCharacter>()->GetCapsuleComponent();
  const FVector SpawnLocation(Pos.X,Pos.Y,Origin.Z+Capsule->GetScaledCapsuleHalfHeight()+2.f);
  FActorSpawnParameters SpawnParams;
  SpawnParams.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
  Human=GetWorld()->SpawnActor<AWordQuestFirstPersonCharacter>(SpawnLocation,FRotator(0,Rot.Yaw,0),SpawnParams);
  if(Human)PC->Possess(Human);
 }
 if(!Human)
 {
  Error=FString::Printf(TEXT("Scene %s could not spawn the player."),*Id);
  return;
 }
 if(ViewCamera){ViewCamera->Destroy();ViewCamera=nullptr;}
 Human->PlaceView(FVector(Pos.X,Pos.Y,Origin.Z+Human->StandingEyeHeight),Rot);
 Human->SetHorizontalFov(bPortraitView ? 65.f : 80.f);
 Human->SetSceneExposureBias(static_cast<float>(ExposureBias));
 if(PC->PlayerCameraManager)PC->PlayerCameraManager->UnlockFOV();
 PC->SetViewTargetWithBlend(Human,0.f);LastPlayerPosition=Human->GetActorLocation();
 const FVector SpawnLocation=Human->GetActorLocation();
 UE_LOG(LogTemp,Display,TEXT("WQ 第一人称进入场景：场景=%s，机位=%s，设定坐标=%.1f,%.1f，实际坐标=%.1f,%.1f,%.1f，状态=%s"),*Id,*PlayerShotName,AuthoredPos.X,AuthoredPos.Y,SpawnLocation.X,SpawnLocation.Y,SpawnLocation.Z,*Human->GetFirstPersonState());
 Sentences=MoveTemp(SceneSentences);
 SentenceParagraphs=MoveTemp(SceneParagraphs);
 SentenceVoiceIndices=MoveTemp(SceneVoiceIndices);
 SceneInteractionPrompt=MoveTemp(InteractionPrompt);
 SceneInteractionResult=MoveTemp(InteractionResult);
 SceneInteractionKits=MoveTemp(InteractionKits);
 bSceneInteractionPending=bSceneInteractionDone=bSceneInteractionAcknowledged=false;
 ExerciseReferences=MoveTemp(SceneExercises);
 ChineseSentences.Reset();
 SentenceIndex=0;
 ExerciseIndex=0;
 // Only complete missing layer cues. A cue of one must select the right set before the first frame.
 int32 Cue=0;
 if(!Scene->HasField(TEXT("initial_layer")) && !Scene->HasField(TEXT("then_sentence")) &&
    !Scene->HasField(TEXT("now_sentence")) && GConfig->GetInt(TEXT("RW3.Reveal"),*Id,Cue,GGameIni) &&
    Cue!=0 && Cue>=-Sentences.Num() && Cue<=Sentences.Num())
 {
  if(Cue<0 || Cue==1) Scene->SetStringField(TEXT("initial_layer"),TEXT("now"));
  Scene->SetNumberField(Cue<0?TEXT("then_sentence"):TEXT("now_sentence"),FMath::Abs(Cue));
 }
 LayerReveal=LayerTarget=Field(Scene,TEXT("initial_layer"))==TEXT("now")?1.f:0.f;
 UpdateLayers(LayerReveal);
 UE_LOG(LogTemp,Display,TEXT("已进入教材场景 %s，句子数=%d"),*Id,Sentences.Num());
 const FString PreExercise=Field(Scene,TEXT("pre_exercise"));
 bPreReadingExercise=!PreExercise.IsEmpty();
 if(!bPreReadingExercise) DisplaySentence();
 else if(!OpenExercise(PreExercise)) Error=TEXT("课前练习无法打开 ")+PreExercise;
}
void UWordQuestMemoryDirector::ReportSceneEntryFailure()
{
 UE_LOG(LogTemp,Error,TEXT("教材场景进入失败：%s"),*Error);
 SetMessage(TEXT("场景加载失败。"));
}
void UWordQuestMemoryDirector::DisplaySentence()
{
 Narration.Stop();
 NarrationDuration=0;
 bAwaitingSceneAdvance=false;
 SentenceClock=0;ReadingGaze=0;if(!Sentences.IsValidIndex(SentenceIndex)){FinishScene();return;}
 if(const auto* Spoken=NarratedParagraphs.Find(SentenceParagraphs[SentenceIndex]))
 {
  const int32 VoiceIndex=SentenceVoiceIndices[SentenceIndex];
  if(VoiceIndex!=INDEX_NONE&&!Narration.PlaySentence(this,*Spoken,VoiceIndex,NarrationDuration))
   UE_LOG(LogTemp,Error,TEXT("无法播放教材旁白 %s"),*Spoken->WavePath);
 }
 CurrentSentence=Sentences[SentenceIndex];ReloadCurrentHighlights();auto Scene=Scenes[SceneIndex]->AsObject();
 double RevealSentence=0;
 if(Scene->TryGetNumberField(TEXT("then_sentence"),RevealSentence))
 {
  if(SentenceIndex+1>=int32(RevealSentence))LayerTarget=0;
 }
 else if(Scene->TryGetNumberField(TEXT("now_sentence"),RevealSentence))
 {
  if(SentenceIndex+1>=int32(RevealSentence))LayerTarget=1;
 }
 else if(Section==TEXT("section_b"))
 {
  const FString Lower=CurrentSentence.ToLower();
  if(Lower.Contains(TEXT("now"))||Lower.Contains(TEXT("today"))||Lower.Contains(TEXT("these days")))LayerTarget=1;
 }
 UI->ShowMemory(Field(Scene,TEXT("title")),CurrentSentence,bChinese?TEXT("中文译文尚未提供"):TEXT(""),TEXT(""));ClearWordFocus();
}
void UWordQuestMemoryDirector::ClearWordFocus()
{
 if(WordFragment)
 {
  if(auto* Actor=GazeActor.Get())
  {
   TInlineComponentArray<UPrimitiveComponent*> Components(Actor);
   for(auto* Component:Components)
    Component->SetRenderCustomDepth(false);
  }
  WordFragment->Destroy();
  WordFragment=nullptr;
 }
 GazeActor.Reset();
 GazeWord.Reset();
 GazeClock=HoldClock=0;
 bProbeGazeOverride=false;
}
void UWordQuestMemoryDirector::UpdateLayers(float Reveal)
{
 const auto* Actors=ActorsBySet.Find(ActiveSet);
 if(!Actors) return;
 for(const auto& ActorRef:*Actors)
 {
  AActor* Actor=ActorRef.Get();
  if(!Actor) continue;
  const bool bThen=Actor->ActorHasTag(TEXT("layer:then"));
  const bool bNow=Actor->ActorHasTag(TEXT("layer:now"));
  if(!bThen&&!bNow) continue;
  const float Amount=bNow?Reveal:1.f-Reveal;
  Actor->SetActorHiddenInGame(Amount<.001f);
  Actor->SetActorEnableCollision(Amount>.5f&&AuthoredActorCollision.FindRef(ActorRef)
    &&!Actor->ActorHasTag(TEXT("environment:sky"))&&!Actor->ActorHasTag(TEXT("environment:fog")));
  TArray<UMeshComponent*> Meshes;Actor->GetComponents(Meshes);
  for(auto* Mesh:Meshes)for(int32 Index=0;Index<Mesh->GetNumMaterials();Index++)
  {auto* MID=Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(Index));if(!MID)MID=Mesh->CreateDynamicMaterialInstance(Index);if(MID)MID->SetScalarParameterValue(TEXT("MemoryReveal"),Amount);}
 }
}
void UWordQuestMemoryDirector::TickComponent(float Delta,ELevelTick Tick,FActorComponentTickFunction* Function)
{
 Super::TickComponent(Delta,Tick,Function);if(!UI)return;
 const float Real=FMath::Min(float(FApp::GetDeltaTime()),.1f);
 LearningTaskRefreshClock-=Real;
 if(LearningTaskRefreshClock<=0)
 {
  UI->SetLearningTask(GetLearningTask());
  LearningTaskRefreshClock=.15f;
 }
 if(bTravelRequested)return;
 if(bInitialInputModePending)
 {
  const auto* Viewport=GetWorld()->GetGameViewport();
  if(Viewport&&Viewport->GetGameViewportWidget().IsValid())
  {
   SetLearningInputMode(bDirectoryOpen||IsExerciseOpen());
   bInitialInputModePending=false;
  }
 }
 const auto* Npc=GetOwner()->FindComponentByClass<UWordQuestNpcDirector>();
 const bool bNpcSpeaking=Npc&&Npc->IsInputActive();
 if(bNarrationPausedForNpc!=bNpcSpeaking)
 {
  bNarrationPausedForNpc=bNpcSpeaking;
  Narration.SetPaused(bDirectoryOpen||bNarrationPausedForNpc);
 }
 if(bNpcSpeaking) return;
 TickWorldInteraction(Real);
 if(bTravelRequested) return;
 if(!FadingFragments.IsEmpty())
 {
  FadeClock+=Real;const float Remaining=1-FMath::Clamp(FadeClock/1.15f,0.f,1.f);
  for(int32 I=0;I<FadingFragments.Num();I++)if(auto A=FadingFragments[I]){A->SetIntensity(Remaining);A->SetActorLocation(A->GetActorLocation()+FVector(0,0,Real*(4+I%4)));}
  for(int32 I=0;I<MemoryDust.Num();I++)if(auto A=MemoryDust[I]){A->SetActorLocation(A->GetActorLocation()+FVector(FMath::Sin(I*.7f)*8,FMath::Cos(I*.9f)*8,10+I%8)*Real);A->SetActorScale3D(FVector(.004f*Remaining));}
  if(Remaining<=0){for(auto A:FadingFragments)if(A)A->Destroy();FadingFragments.Reset();for(auto A:MemoryDust)if(A)A->Destroy();MemoryDust.Reset();}
 }
 if(DistortionClock>0){DistortionClock=FMath::Max(0.f,DistortionClock-Real);if(Grade){Grade->Settings.bOverride_SceneFringeIntensity=true;Grade->Settings.SceneFringeIntensity=DistortionClock*4;Grade->Settings.bOverride_FilmGrainIntensity=true;Grade->Settings.FilmGrainIntensity=DistortionClock*.18;}}
 if(ConvergeClock>0){ConvergeClock=FMath::Max(0.f,ConvergeClock-Real);for(auto A:Fragments)if(A)A->SetActorLocation(FMath::Lerp(A->RestLocation,A->RestLocation+FVector(0,0,8),FMath::Sin((1-ConvergeClock/.6f)*PI)));}
 if(!Error.IsEmpty()||bCompleted||bDirectoryOpen)return;
 if(bTransition)
 {
  TransitionClock+=Real;const float Progress=FMath::Clamp(TransitionClock/3.f,0.f,1.f);const float Envelope=FMath::Sin(Progress*PI);UI->SetDissolve(Envelope);
  if(Grade){Grade->Settings.bOverride_SceneFringeIntensity=true;Grade->Settings.SceneFringeIntensity=Envelope*.8;Grade->Settings.bOverride_FilmGrainIntensity=true;Grade->Settings.FilmGrainIntensity=Envelope*.05;}
  if(Scanline&&UGameplayStatics::GetPlayerCameraManager(this,0)){auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0);Scanline->SetActorLocation(Camera->GetCameraLocation()+Camera->GetCameraRotation().Vector()*100+FRotationMatrix(Camera->GetCameraRotation()).GetUnitAxis(EAxis::Z)*FMath::Lerp(90.f,-90.f,Progress));}
  if(TransitionFragment)TransitionFragment->SetText(FString::Printf(TEXT("MEMORY RECALL\n%04d  /  Destination: 2026"),FMath::RoundToInt(FMath::Lerp(2090.f,2026.f,Progress))));
  if(TransitionClock>=1.5f&&!bTransitionCut)
  {
   bTransitionCut=true;
   const int32 PreviousIndex=SceneIndex;
   const FName PreviousSet=ActiveSet;
   const float PreviousReveal=LayerReveal;
   ++SceneIndex;
   EnterScene();
   if(!Error.IsEmpty())
   {
    SceneIndex=PreviousIndex;
    if(ActiveSet!=PreviousSet)
    {
     ActivateSceneSet(PreviousSet);
     UpdateLayers(PreviousReveal);
    }
    FinishTransition();
    ReportSceneEntryFailure();
    return;
   }
  }
  if(bCompleted||(Progress>=1&&bTransitionCut)) FinishTransition();
  return;
 }
 if(UGameplayStatics::IsGamePaused(this)||bExerciseSuspended||bSceneInteractionPending||(bSceneInteractionDone&&!bSceneInteractionAcknowledged))return;
 if(!FMath::IsNearlyEqual(LayerReveal,LayerTarget,.001f)){LayerReveal=FMath::FInterpConstantTo(LayerReveal,LayerTarget,Real,.65f);UpdateLayers(LayerReveal);}
 SentenceClock+=Real;
 const auto* PC=UGameplayStatics::GetPlayerController(this,0);const FVector Position=PC&&PC->GetPawn()?PC->GetPawn()->GetActorLocation():LastPlayerPosition;
 const bool bReady=NarrationDuration>0
  ? SentenceClock>=NarrationDuration+.35f
  : SentenceClock>FMath::Max(3.5f,CurrentSentence.Len()*.055f)&&(ReadingGaze>.6f||FVector::Dist(Position,LastPlayerPosition)>24);
 if(bReady&&Sentences.IsValidIndex(SentenceIndex+1))
 {
  LastPlayerPosition=Position;
  Advance();
 }
 else if(bReady&&!bAwaitingSceneAdvance&&Sentences.IsValidIndex(SentenceIndex))
 {
  // Leave the final line on screen and let the player finish exploring.
  bAwaitingSceneAdvance=true;
  RebuildWorldFragments();
 }
 UI->SetCompleteness((SceneIndex+(Sentences.IsEmpty()?0.f:float(SentenceIndex)/Sentences.Num()))/FMath::Max(1,Scenes.Num()));
}
void UWordQuestMemoryDirector::FinishTransition()
{
 bTransition=false;
 bTransitionCut=false;
 TransitionClock=0;
 DistortionClock=0;
 UI->SetDissolve(0);
 if(!bDirectoryOpen) UI->SetExercisePresentation(IsExerciseOpen(),!UI->IsExercise());
 if(TransitionFragment){TransitionFragment->Destroy();TransitionFragment=nullptr;}
 if(Scanline){Scanline->Destroy();Scanline=nullptr;}
 if(Grade)
 {
  Grade->Settings.bOverride_SceneFringeIntensity=false;
  Grade->Settings.bOverride_FilmGrainIntensity=false;
 }
}
const TCHAR* UWordQuestMemoryDirector::GetWorldInputBlockReason() const
{
 if(!UI) return TEXT("initializing");
 if(bTravelRequested) return TEXT("travel");
 if(bTransition) return TEXT("transition");
 if(bDirectoryOpen) return TEXT("directory");
 if(IsExerciseOpen()||bEditingWorldText) return TEXT("exercise");
 if(!Error.IsEmpty()) return TEXT("error");
 return nullptr;
}
FString UWordQuestMemoryDirector::GetLearningTask() const
{
 if(bTravelRequested||bTransition) return TEXT("回忆切换中…");
 if(bDirectoryOpen) return TEXT("教材目录 · 点选篇章 · Esc 返回");
 if(!Error.IsEmpty()) return TEXT("当前场景无法继续 · P 打开教材目录");
 if(bNarrationPausedForNpc) return TEXT("英语对话 · 用英文回复 · Esc 结束");
 if(bExerciseSuspended) return TEXT("练习已暂离 · Enter 返回原题");
 if(IsExerciseOpen()) return UI->GetExerciseLearningTask();
 if(bCompleted)
 {
  if(CanReturnTo2090()) return TEXT("第一单元完成 · Enter 返回 2090");
  return ArticleRoute.Next().IsAvailable()?TEXT("本篇完成 · Enter 读下一篇"):TEXT("本篇完成 · P 打开教材目录");
 }
 if(bSceneInteractionPending) return SceneInteractionPrompt+TEXT(" · 对准道具标签，点击或按 Enter");
 if(bSceneInteractionDone&&!bSceneInteractionAcknowledged) return TEXT("场景任务完成 · Enter 继续");
 if(bAwaitingSceneAdvance)
 {
  const TCHAR* Next=TEXT("Enter 继续回忆");
  if(!SceneInteractionKits.IsEmpty()&&!bSceneInteractionDone) Next=TEXT("Enter 开始场景任务");
  else if(ExerciseReferences.IsValidIndex(ExerciseIndex)) Next=TEXT("Enter 开始练习");
  return FString::Printf(TEXT("本幕阅读完成 · %s%s"),Next,NarrationDuration>0?TEXT(" · R 重听最后一句"):TEXT(""));
 }
 if(WordFragment&&!GazeWord.IsEmpty()&&!RememberedWords.Contains(GazeWord))
  return TEXT("查词 · ")+GazeWord+TEXT(" · 长按鼠标左键收藏");
 if(Sentences.IsValidIndex(SentenceIndex))
  return FString::Printf(TEXT("%c 篇 · 第 %d/%d 幕 · 第 %d/%d 句\n%s · Enter 下一句 · 注视高亮词查义"),
   TCHAR('A'+ArticleRoute.GetSectionIndex()),SceneIndex+1,Scenes.Num(),SentenceIndex+1,Sentences.Num(),
   NarrationDuration>0?TEXT("跟读英文 · R 重听"):TEXT("试着读出英文"));
 return TEXT("");
}
void UWordQuestMemoryDirector::ReplayCurrentSentence()
{
 if(!bDirectoryOpen&&!bExerciseSuspended&&!IsExerciseOpen()&&!bTransition&&!bTravelRequested&&
    !bCompleted&&!bNarrationPausedForNpc&&Error.IsEmpty()&&Sentences.IsValidIndex(SentenceIndex))
  DisplaySentence();
}
void UWordQuestMemoryDirector::Advance(){if(bExerciseSuspended){SetExerciseOpen(true);return;}if(bTransition||bCompleted||bSceneInteractionPending||(bSceneInteractionDone&&!bSceneInteractionAcknowledged)||!Error.IsEmpty()||UGameplayStatics::IsGamePaused(this))return;++SentenceIndex;DisplaySentence();}
void UWordQuestMemoryDirector::FinishScene()
{
 if(!SceneInteractionKits.IsEmpty()&&!bSceneInteractionDone)
 {
  bSceneInteractionPending=true;
  CurrentSentence.Reset();
  ClearWordFocus();
  SetMessage(SceneInteractionPrompt);
  return;
 }
 if(ExerciseReferences.IsValidIndex(ExerciseIndex))
 {if(!OpenExercise(ExerciseReferences[ExerciseIndex])){Error=TEXT("Exercise unavailable: ")+ExerciseReferences[ExerciseIndex];SetMessage(Error);}return;}
 BeginTransition();
}
void UWordQuestMemoryDirector::CompleteArticle()
{
 bCompleted=true;
 CurrentSentence.Reset();
 ClearWordFocus();
 if(auto* Instance=GetWorld()->GetGameInstance())
  if(auto* Session=Instance->GetSubsystem<UWordQuestTextbookSession>())
   Session->CompleteArticle(Unit,ArticleRoute.GetSectionIndex());
 if(UI) UI->SetCompleteness(1);
 SetMessage(CanReturnTo2090()?TEXT("第一单元 · 回忆完整"):TEXT("篇章回忆已恢复"));
}
bool UWordQuestMemoryDirector::CanReturnTo2090() const
{
 if(Unit!=1||!bCompleted) return false;
 const auto* Instance=GetWorld()->GetGameInstance();
 const auto* Session=Instance?Instance->GetSubsystem<UWordQuestTextbookSession>():nullptr;
 return Session&&Session->IsUnitComplete(Unit);
}
void UWordQuestMemoryDirector::ContinueFromCompletion()
{
 if(CanReturnTo2090())
 {
  HandleWorldAction(FWordQuestArticleRoute::ReturnTo2090Action);
  return;
 }
 const auto Next=ArticleRoute.Next();
 if(Next.IsAvailable()) HandleWorldAction(Next.GetDirectoryAction());
 else ToggleDirectory();
}
void UWordQuestMemoryDirector::BeginTransition()
{
 if(SceneIndex+1>=Scenes.Num()){CompleteArticle();return;}
 if(bTransition) FinishTransition();
 bTransition=true;bTransitionCut=false;TransitionClock=0;
 if(UI) UI->SetExercisePresentation(false,false);
 ClearWorldFragments(true);
 auto* PC=UGameplayStatics::GetPlayerController(this,0);if(PC&&PC->PlayerCameraManager)
 {
  APlayerCameraManager* Camera=PC->PlayerCameraManager;const FVector Location=Camera->GetCameraLocation()+Camera->GetCameraRotation().Vector()*155;
  TransitionFragment=GetWorld()->SpawnActor<AWordQuestMemoryFragment>(Location,(Camera->GetCameraLocation()-Location).Rotation());
  TransitionFragment->Setup(UI,{TEXT("MEMORY RECALL\n2090  /  Destination: 2026"),-30,26,false},false,FVector2D(1250,260));
  Scanline=GetWorld()->SpawnActor<AActor>(Location,Camera->GetCameraRotation());auto* Strip=NewObject<UStaticMeshComponent>(Scanline);Scanline->SetRootComponent(Strip);Strip->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));Strip->SetCollisionEnabled(ECollisionEnabled::NoCollision);Strip->SetCastShadow(false);Strip->RegisterComponent();Scanline->SetActorScale3D(FVector(.001f,2.7f,.0015f));
  if(auto* Parent=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Memory/Materials/M_TextbookRevealSolid.M_TextbookRevealSolid"))){auto* Glow=UMaterialInstanceDynamic::Create(Parent,this);Glow->SetVectorParameterValue(TEXT("BaseColor"),FLinearColor(.4,.65,.7));Glow->SetVectorParameterValue(TEXT("EmissiveColor"),FLinearColor(.6,.9,1));Glow->SetScalarParameterValue(TEXT("MemoryReveal"),1);Strip->SetMaterial(0,Glow);}

 }

}
bool UWordQuestMemoryDirector::OpenExercise(const FString& Reference)
{
 FString Id=Reference,Numbers;int32 First=0,Last=0;
 if(Reference.Split(TEXT("#"),&Id,&Numbers))
 {FString A,B;if(Numbers.Split(TEXT("-"),&A,&B)){First=FCString::Atoi(*A);Last=FCString::Atoi(*B);if(First<1||Last<First)return false;}else{First=FCString::Atoi(*Numbers);if(First<1)return false;}}
 for(auto Value:Exercises)
 {
  auto Exercise=Value->AsObject();if(Field(Exercise,TEXT("id"))!=Id)continue;
  Narration.Stop();
  NarrationDuration=0;
  if(!UI||!UI->ShowExercise(Exercise,First,Last))return false;
  ClearWordFocus();
  SetExerciseOpen(true);
  return true;
 }
 return false;
}
void UWordQuestMemoryDirector::ExerciseCompleted()
{
 if(UI) UI->SetExercisePresentation(false,false);
 bExerciseSuspended=false;
 UGameplayStatics::SetGamePaused(this,false);
 SetLearningInputMode(false);
 if(Grade) Grade->Settings.bOverride_ColorSaturation=false;
 bEditingWorldText=false;
 if(bPreReadingExercise)
 {
  bPreReadingExercise=false;
  DisplaySentence();
  return;
 }
 ++ExerciseIndex;
 FinishScene();
}
void UWordQuestMemoryDirector::SetChineseEnabled(bool Enabled){bChinese=Enabled;if(UI&&!UI->IsExercise()&&Error.IsEmpty()&&!bCompleted)DisplaySentence();}
void UWordQuestMemoryDirector::SetMessage(const FString& Message){if(UI)UI->ShowMemory(TEXT("MEMORY RECALL"),Message,TEXT(""),TEXT(""));}
FString UWordQuestMemoryDirector::GetPlaybackState()const
{
 int32 WorldFragments=0,WorldSpace=0,SentenceFragments=0,ChoiceFragments=0,QuestionFragments=0;
 for(auto A:Fragments)if(A){WorldFragments++;if(A->IsWorldSpace())WorldSpace++;
  if(A->ActorHasTag(TEXT("memory_sentence")))SentenceFragments++;
  if(A->ActorHasTag(TEXT("memory_choice_fragment")))ChoiceFragments++;
  if(A->ActorHasTag(TEXT("memory_question")))QuestionFragments++;}
 return FString::Printf(TEXT("unit=%d section=%s scene=%d sentence=%d paused=%d transition=%d world_fragments=%d world_space_fragments=%d word_fragment=%d sentence_fragments=%d choice_fragments=%d question_fragments=%d screen_ui=%d progress_ring=%d world_input=%d gaze=%s gaze_clock=%.2f hold_clock=%.2f remembered=%d distortion=%.2f error=%s"),
  Unit,*Section,SceneIndex,SentenceIndex,UGameplayStatics::IsGamePaused(this),bTransition,WorldFragments,WorldSpace,WordFragment?1:0,SentenceFragments,ChoiceFragments,QuestionFragments,CountVisibleScreenWidgets(),(UI&&UI->IsInViewport())?1:0,bEditingWorldText,*GazeWord,GazeClock,HoldClock,RememberedWords.Num(),DistortionClock,*Error);
}
FString UWordQuestMemoryDirector::GetImmersiveState()const
{
 int32 HighlightedFragments=0;
 for(auto A:Fragments)if(A&&A->GetHighlightWords().Num()>0)HighlightedFragments++;
 FString GazeName=TEXT("none");if(AActor* GazePtr=GazeActor.Get())GazeName=GazePtr->GetName();
 return GetPlaybackState()+FString::Printf(TEXT(" gaze_override=%d gaze_actor=%s fading_fragments=%d memory_dust=%d transition_cut=%d directory_open=%d highlight_forms=%d highlight_words=%d highlighted_fragments=%d"),bProbeGazeOverride?1:0,*GazeName,FadingFragments.Num(),MemoryDust.Num(),bTransitionCut?1:0,bDirectoryOpen?1:0,CurrentHighlightForms.Num(),CurrentHighlightWords.Num(),HighlightedFragments);
}
int32 UWordQuestMemoryDirector::CountVisibleScreenWidgets()const
{
 int32 Count=0;
 for(TObjectIterator<UUserWidget> It;It;++It)
 {
  UUserWidget* W=*It;
  if(!W||!W->IsInViewport())continue;
  if(Cast<UWordQuestExerciseWidget>(W))continue; // 后端控制器：只画完整度环，不算屏幕 UI
  const ESlateVisibility V=W->GetVisibility();
  if(V==ESlateVisibility::Collapsed||V==ESlateVisibility::Hidden)continue;
  Count++;
 }
 return Count;
}
FString UWordQuestMemoryDirector::GetViewHit()const
{
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC||!PC->PlayerCameraManager)return TEXT("none");
 FVector Start=PC->PlayerCameraManager->GetCameraLocation(),Dir=PC->PlayerCameraManager->GetCameraRotation().Vector();
 FHitResult Hit;FCollisionQueryParams Query(SCENE_QUERY_STAT(MemoryGazeDebug),true);if(PC->GetPawn())Query.AddIgnoredActor(PC->GetPawn());
 const FString Where=FString::Printf(TEXT("cam=%.0f,%.0f,%.0f dir=%.2f,%.2f,%.2f "),Start.X,Start.Y,Start.Z,Dir.X,Dir.Y,Dir.Z);
 if(!GetWorld()||!GetWorld()->LineTraceSingleByChannel(Hit,Start,Start+Dir*1500,ECC_Visibility,Query))return Where+TEXT("none");
 const auto* HitActor=Hit.GetActor();
 if(!HitActor)return Where+TEXT("none");
 FString Tags;for(FName Tag:HitActor->Tags)Tags+=Tag.ToString()+TEXT(";");
 return Where+HitActor->GetActorNameOrLabel()+TEXT("|")+Tags;
}
bool UWordQuestMemoryDirector::AimAtWordTag(const FString& Word)
{
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC||!PC->PlayerCameraManager||Word.IsEmpty())return false;
 for(TActorIterator<AActor> It(GetWorld());It;++It)
 {
  for(FName Tag:It->Tags)
  {
   FString Candidate=Tag.ToString();
   if(!Candidate.RemoveFromStart(TEXT("word:")))continue;
   if(Candidate.StartsWith(TEXT("rw3_u"))&&Candidate.Len()>8)Candidate=Candidate.Mid(8);
   Candidate.ReplaceInline(TEXT("_"),TEXT(" "));
   if(!Candidate.Equals(Word,ESearchCase::IgnoreCase)&&!Candidate.Contains(Word,ESearchCase::IgnoreCase))continue;
   FVector Origin,Extent;It->GetActorBounds(false,Origin,Extent);
   if(auto* Human=Cast<AWordQuestFirstPersonCharacter>(PC->GetPawn())){PC->SetControlRotation((Origin-Human->GetEyeWorldLocation()).Rotation());return true;}
   if(ViewCamera){ViewCamera->SetActorRotation((Origin-ViewCamera->GetActorLocation()).Rotation());PC->SetViewTargetWithBlend(ViewCamera,0.1f);return true;}
   PC->SetControlRotation((Origin-PC->PlayerCameraManager->GetCameraLocation()).Rotation());
   return true;
  }
 }
 return false;
}
void UWordQuestMemoryDirector::ProbeSetHolding(bool bHolding){bProbeHolding=bHolding;}
bool UWordQuestMemoryDirector::SkipTransition(){if(!bTransition)return false;TransitionClock=3;return true;}
bool UWordQuestMemoryDirector::RunExerciseProbe(const FString& Kind)
{
 if(Kind.IsEmpty()) return IsExerciseOpen()&&UI->ProbeAnswer();
 for(auto Value:Exercises){auto Exercise=Value->AsObject();if(Field(Exercise,TEXT("kind"))==Kind&&UI->ShowExercise(Exercise,Kind==TEXT("banked_cloze")?0:1)){UGameplayStatics::SetGamePaused(this,true);return UI->ProbeAnswer();}}return false;
}
FString UWordQuestMemoryDirector::GetExerciseResult()const{return UI?UI->Result():TEXT("No UI");}
void UWordQuestMemoryDirector::FinishExerciseProbe(){if(UI)UI->HandleAction(-3);}
bool UWordQuestMemoryDirector::CaptureEvidence(const FString& Name){return CaptureResponsiveUI(1280,720,Name);}
bool UWordQuestMemoryDirector::CaptureTo(const FString& Folder,int32 Width,int32 Height,const FString& Name)
{
 if(Name.Contains(TEXT(".."))||Name.Contains(TEXT("/"))||Folder.Contains(TEXT(".."))||Width<320||Height<320||Width>4096||Height>4096)return false;
 const FString Absolute=FPaths::ProjectDir()/Folder;IFileManager::Get().MakeDirectory(*Absolute,true);
 return UWordQuestRenderDiagnostics::RequestWorldCapture(this,Width,Height,Absolute/(Name+TEXT(".png")));
}
bool UWordQuestMemoryDirector::CaptureResponsiveUI(int32 Width,int32 Height,const FString& Name)
{return CaptureTo(TEXT("Saved/QA/c9-exercises"),Width,Height,Name);}
bool UWordQuestMemoryDirector::CaptureEvidenceIn(const FString& Folder,const FString& Name)
{return CaptureTo(Folder,1280,720,Name);}
bool UWordQuestMemoryDirector::CaptureScreenEvidenceIn(const FString& Folder,const FString& Name,bool bIncludeUI)
{
 // 视口截图：包含玩家视角和世界内 Widget（字幕/断片/玻璃质感），SceneCapture2D 拍不到 Slate Widget。
 if(Name.Contains(TEXT(".."))||Name.Contains(TEXT("/"))||Folder.Contains(TEXT("..")))return false;
 const FString Absolute=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/Folder/(Name+TEXT(".png")));
 IFileManager::Get().MakeDirectory(*FPaths::GetPath(Absolute),true);
 FScreenshotRequest::RequestScreenshot(Absolute,bIncludeUI,false);
 return true;
}
bool UWordQuestMemoryDirector::CaptureResponsiveEvidenceIn(const FString& Folder,int32 Width,int32 Height,const FString& Name)
{return CaptureTo(Folder,Width,Height,Name);}

void UWordQuestMemoryDirector::ClearWorldFragments(bool Dissolve)
{
 if(Dissolve)
 {
  for(auto A:FadingFragments)if(A)A->Destroy();FadingFragments.Reset();
  for(auto A:MemoryDust)if(A)A->Destroy();MemoryDust.Reset();
  for(auto A:Fragments)if(A){A->Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);FadingFragments.Add(A);}
  FadeClock=0;
  if(!FadingFragments.IsEmpty())
  {
   const FVector Center=FadingFragments[0]->GetActorLocation();auto* Mesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
   auto* Parent=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Memory/Materials/M_TextbookRevealSolid.M_TextbookRevealSolid"));
   UMaterialInstanceDynamic* Glow=Parent?UMaterialInstanceDynamic::Create(Parent,this):nullptr;
   if(Glow){Glow->SetVectorParameterValue(TEXT("BaseColor"),FLinearColor(.5,.7,.75));Glow->SetVectorParameterValue(TEXT("EmissiveColor"),FLinearColor(.3,.6,.7));Glow->SetScalarParameterValue(TEXT("MemoryReveal"),1);}
   for(int32 I=0;I<32;I++)
   {
    const FVector Position=Center+FVector(FMath::Sin(I*2.4f)*14,FMath::Cos(I*1.7f)*48,(I%7)*3);auto* Dust=GetWorld()->SpawnActor<AActor>();
    auto* C=NewObject<UStaticMeshComponent>(Dust);Dust->SetRootComponent(C);C->SetStaticMesh(Mesh);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);C->SetCastShadow(false);if(Glow)C->SetMaterial(0,Glow);C->RegisterComponent();Dust->SetActorLocation(Position);Dust->SetActorScale3D(FVector(.004f));Dust->Tags.Add(TEXT("memory_light_dust"));MemoryDust.Add(Dust);
   }
  }
 }
 else for(auto A:Fragments)if(A)A->Destroy();
 Fragments.Reset();
 FocusedFragment=0;
 if(bEditingWorldText&&FSlateApplication::IsInitialized())
  FSlateApplication::Get().SetAllUserFocusToGameViewport();
 bEditingWorldText=false;
}
void UWordQuestMemoryDirector::RebuildWorldFragments()
{
 if(!UI||bDirectoryOpen)return;
 const bool bExercise=UI->IsExercise();
 UI->SetExercisePresentation(IsExerciseOpen(),!bExercise&&!bTransition);
 auto* PC=UGameplayStatics::GetPlayerController(this,0);if(!PC||!PC->PlayerCameraManager)return;
 ClearWorldFragments(!bExercise);
 if(bExercise) return;
 FVector Eye;
 FRotator View;
 if(PC->GetPawn())
 {
  Eye=PC->GetPawn()->GetPawnViewLocation();
  View=PC->GetControlRotation();
 }
 else
 {
  PC->GetPlayerViewPoint(Eye,View);
 }
 const FVector Forward=View.Vector(),Right=FRotationMatrix(View).GetUnitAxis(EAxis::Y),Up=FRotationMatrix(View).GetUnitAxis(EAxis::Z);
 const float PanelDistance=bCompleted?155.f:285.f;
 FVector Anchor=Eye+Forward*PanelDistance;
 if(bSceneInteractionPending)
 {
  BuildSceneInteraction(Eye);
  return;
 }
 auto Elements=UI->WorldElements();
 if(bAwaitingSceneAdvance&&!UI->IsExercise()&&!bCompleted&&Error.IsEmpty())
  Elements.Add({TEXT("继续 · Enter"),-1,20,false});
 if(bSceneInteractionDone&&!bSceneInteractionAcknowledged)
  Elements.Add({TEXT("继续回忆"),FWordQuestArticleRoute::AcknowledgeSceneAction,22,false});
 if(!TravelMessage.IsEmpty()) Elements.Insert({TravelMessage,MIN_int32,22,false},0);
 if(bCompleted)
 {
  const auto Next=ArticleRoute.Next();
  if(CanReturnTo2090()) Elements.Add({TEXT("返回 2090"),FWordQuestArticleRoute::ReturnTo2090Action,23,false});
  else if(Next.IsAvailable()) Elements.Add({TEXT("继续 · ")+Next.GetLabel(),Next.GetDirectoryAction(),23,false});
  Elements.Add({TEXT("Textbook directory"),FWordQuestArticleRoute::OpenDirectoryAction,22,false});
 }
 else if(!Error.IsEmpty())
 {
  Elements.Add({TEXT("教材目录"),FWordQuestArticleRoute::OpenDirectoryAction,22,false});
 }

 const auto* Actors=ActorsBySet.Find(ActiveSet);
 if(!bCompleted&&Error.IsEmpty()&&Actors)
 {
  for(const auto& ActorRef:*Actors)
  {
   const AActor* Actor=ActorRef.Get();
   if(!Actor||Actor->IsHidden()) continue;
   for(const FName Tag:Actor->Tags)
   {
    FString Role=Tag.ToString();
    if(Role.RemoveFromStart(TEXT("actor:"))&&CurrentSentence.Contains(Role,ESearchCase::IgnoreCase))
    {
     Anchor=Actor->GetActorLocation()+FVector(0,0,145)+Right*65;
     break;
    }
    FString Word=Tag.ToString();
    if(Word.RemoveFromStart(TEXT("word:"))&&CurrentSentence.Contains(Word,ESearchCase::IgnoreCase))
    {
     FVector Origin,Extent;
     Actor->GetActorBounds(false,Origin,Extent);
     Anchor=Origin+FVector(0,0,FMath::Min(Extent.Z,70.)+32)+Right*38;
     break;
    }
   }
  }
 }
 int32 Row=0;
 for(auto& Element:Elements)
 {
  const bool bSourceSentence=!CurrentSentence.IsEmpty()&&Element.Text==CurrentSentence;
  if(bSourceSentence)
  {
   if(CurrentHighlightForms.IsEmpty()) continue;
   Element.Text=FString::Join(CurrentHighlightForms,TEXT("   "));
   Element.Highlights=CurrentHighlightForms;
   Element.HighlightWords=CurrentHighlightWords;
  }
  const FVector Location=Anchor-Up*(Row++*30+22);
  if(auto* Fragment=GetWorld()->SpawnActor<AWordQuestMemoryFragment>(Location,(Eye-Location).Rotation()))
  {
   Fragment->Setup(UI,Element,false,FVector2D(1100,FMath::Clamp(140.f+Element.Text.Len()*1.3f,180.f,520.f)));
   if(bSourceSentence) Fragment->Tags.Add(TEXT("memory_sentence"));
   Fragments.Add(Fragment);
  }
 }
}

void UWordQuestMemoryDirector::BuildSceneInteraction(const FVector& Eye)
{
 const auto* Actors=ActorsBySet.Find(ActiveSet);
 if(!Actors) return;
 TSet<FName> BuiltKits;
 for(const auto& Ref:*Actors)
 {
  auto* Prop=Ref.Get();
  if(!Prop||Prop->IsHidden()) continue;
  const FName* Kit=SceneInteractionKits.FindByPredicate([Prop](FName Candidate){return Prop->ActorHasTag(Candidate);});
  if(!Kit||BuiltKits.Contains(*Kit)) continue;
  FVector Center, Bounds;
  Prop->GetActorBounds(false,Center,Bounds);
  const FVector TowardPlayer=(Eye-Center).GetSafeNormal2D();
  const double SurfaceOffset=FMath::Abs(TowardPlayer.X)*Bounds.X+FMath::Abs(TowardPlayer.Y)*Bounds.Y;
  const FVector Label=Center+TowardPlayer*(SurfaceOffset+8)+FVector(0,0,Bounds.Z+18);
  if(auto* Fragment=GetWorld()->SpawnActor<AWordQuestMemoryFragment>(Label,(Eye-Label).Rotation()))
  {
   const FString Prompt=SceneInteractionKits.Num()==1?SceneInteractionPrompt
    : (*Kit==FName(TEXT("kit:car"))?TEXT("手机叫车"):TEXT("扫码解锁单车"));
   Fragment->Setup(UI,{Prompt,FWordQuestArticleRoute::SceneInteractionAction,24,false},false,FVector2D(760,150));
   Fragment->Tags.Add(TEXT("memory_scene_interaction"));
   Fragments.Add(Fragment);
   BuiltKits.Add(*Kit);
  }
 }
}
void UWordQuestMemoryDirector::ReloadCurrentHighlights()
{
 CurrentHighlightForms.Reset();CurrentHighlightWords.Reset();
 if(!Scenes.IsValidIndex(SceneIndex)||!SentenceParagraphs.IsValidIndex(SentenceIndex))return;
 const int32 ParagraphIndex=SentenceParagraphs[SentenceIndex];
 auto Scene=Scenes[SceneIndex]->AsObject();
 const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
 if(!Scene->TryGetArrayField(TEXT("text_words"),Entries))return;
 for(const auto& Value:*Entries)
 {
  auto Entry=Value->AsObject();
  if(int32(Entry->GetNumberField(TEXT("paragraph")))!=ParagraphIndex)continue;
  const FString Form=Entry->GetStringField(TEXT("form"));
  const FString Word=Entry->GetStringField(TEXT("word"));
  if(Form.IsEmpty()||!CurrentSentence.Contains(Form,ESearchCase::IgnoreCase))continue;
  if(!CurrentHighlightForms.Contains(Form)){CurrentHighlightForms.Add(Form);CurrentHighlightWords.Add(Word);}
 }
}
bool UWordQuestMemoryDirector::ProbeGazeSentenceFragment()
{
 for(auto A:Fragments)
  if(A&&A->ActorHasTag(TEXT("memory_sentence")))
  {
   const TArray<FString>& Words=A->GetHighlightWords();
   if(!Words.IsEmpty())
   {
    ClearWordFocus();
    GazeActor=A;
    GazeWord=Words[0];
    bProbeGazeOverride=true;
    return true;
   }
  }
 return false;
}
bool UWordQuestMemoryDirector::AimAtSentenceFragment()
{
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC||!PC->PlayerCameraManager)return false;
 for(TActorIterator<AActor> It(GetWorld());It;++It)
 {
  if(!It->ActorHasTag(TEXT("memory_sentence")))continue;
  const FVector To=It->GetActorLocation();
  if(ViewCamera)
  {
   ViewCamera->SetActorRotation((To-ViewCamera->GetActorLocation()).Rotation());
   PC->SetViewTargetWithBlend(ViewCamera,0.1f);
   return true;
  }
  PC->SetControlRotation((To-PC->PlayerCameraManager->GetCameraLocation()).Rotation());
  return true;
 }
 return false;
}
void UWordQuestMemoryDirector::PersistRememberedWord(const FString& Word)
{
 const bool QA=FPlatformMisc::GetEnvironmentVariable(TEXT("WQ_TEXTBOOK_ENGINE_QA"))==TEXT("1");
 FString Path=FPaths::ProjectSavedDir()/(QA?TEXT("Player/Notebook.qa.json"):TEXT("Player/Notebook.json"));
 FString Text;TSharedPtr<FJsonObject> Root=MakeShared<FJsonObject>();
 if(FFileHelper::LoadFileToString(Text,*Path))
 {
  TSharedPtr<FJsonObject> Existing;
  if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Existing)&&Existing)Root=Existing;
 }
 TArray<TSharedPtr<FJsonValue>> Words;
 const TArray<TSharedPtr<FJsonValue>>* Old=nullptr;
 if(Root->TryGetArrayField(TEXT("words"),Old))Words=*Old;
 auto Entry=MakeShared<FJsonObject>();
 Entry->SetStringField(TEXT("word"),Word);
 Entry->SetStringField(TEXT("phonetic"),Phonetics.FindRef(Word.ToLower()));
 Entry->SetStringField(TEXT("meaning"),Meanings.FindRef(Word.ToLower()));
 Entry->SetStringField(TEXT("savedAt"),FDateTime::UtcNow().ToIso8601());
 Words.Add(MakeShared<FJsonValueObject>(Entry));
 Root->SetArrayField(TEXT("words"),Words);
 Text.Reset();FJsonSerializer::Serialize(Root,TJsonWriterFactory<>::Create(&Text));
 IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path),true);
 if(FFileHelper::SaveStringToFile(Text,*(Path+TEXT(".tmp"))))IFileManager::Get().Move(*Path,*(Path+TEXT(".tmp")),true,true);
}
void UWordQuestMemoryDirector::NotifyExerciseAttempt(bool Accepted)
{
 if(Accepted)ConvergeClock=.6f;else DistortionClock=.75f;
}
void UWordQuestMemoryDirector::ShowWord(AActor* Actor,const FString& Word)
{
 if(!Actor||WordFragment)return;
 auto* PC=UGameplayStatics::GetPlayerController(this,0);if(!PC||!PC->PlayerCameraManager)return;
 // Project the gaze hint above the subject at a consistent angular size, even for close-ups.
 APlayerCameraManager* Camera=PC->PlayerCameraManager;
 const FRotator View=Camera->GetCameraRotation();
 const FRotationMatrix Basis(View);
 const FString Key=Word.ToLower();
 const FString Pronunciation=Phonetics.FindRef(Key);
 const FString Meaning=Meanings.FindRef(Key);
 const FString Text=Word+TEXT("\n")+Pronunciation+TEXT("\n")+Meaning;
 const int32 Width=FMath::Clamp(52+FMath::Max3(Word.Len()*25,Pronunciation.Len()*24,Meaning.Len()*40),368,650);
 const int32 Lines=FMath::DivideAndRoundUp(Meaning.Len()*40,Width-36)+FMath::DivideAndRoundUp(Pronunciation.Len()*24,Width-36);
 const FVector2D Size(Width,215+FMath::Max(0,Lines-2)*60);
 int32 ScreenWidth=0,ScreenHeight=0;
 PC->GetViewportSize(ScreenWidth,ScreenHeight);
 const double Aspect=ScreenWidth>0?double(ScreenHeight)/ScreenWidth:9./16.;
 const double HalfWidth=83.;
 const double Distance=HalfWidth/FMath::Tan(FMath::DegreesToRadians(Camera->GetFOVAngle()*.5));
 const FVector Location=Camera->GetCameraLocation()+View.Vector()*Distance
  -Basis.GetUnitAxis(EAxis::Y)*(HalfWidth-Size.X*.0375-6.)
  +Basis.GetUnitAxis(EAxis::Z)*FMath::Max(0.,HalfWidth*Aspect-Size.Y*.0375-5.);
 WordFragment=GetWorld()->SpawnActor<AWordQuestMemoryFragment>(Location,(-View.Vector()).Rotation());
 if(!WordFragment)return;
 WordFragment->Setup(UI,{Text,MIN_int32,30,false},false,Size);
 WordFragment->Tags.Add(TEXT("memory_word"));
 WordFragment->Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 TArray<UPrimitiveComponent*> Components;Actor->GetComponents(Components);for(auto* C:Components){C->SetRenderCustomDepth(true);C->SetCustomDepthStencilValue(1);}
}
void UWordQuestMemoryDirector::TickWorldInteraction(float Real)
{
 auto* PC=UGameplayStatics::GetPlayerController(this,0);if(!PC||!PC->PlayerCameraManager)return;
 if(PC->WasInputKeyJustPressed(EKeys::P)||PC->WasInputKeyJustPressed(EKeys::Gamepad_Special_Right)){ToggleDirectory();return;}
 if(bTransition)
 {
  if(PC->WasInputKeyJustPressed(EKeys::SpaceBar)||PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Bottom))
   SkipTransition();
  return;
 }
 const bool bExercise=IsExerciseOpen();
 if(PC->WasInputKeyJustPressed(EKeys::Escape)||PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right))
 {
  if(bDirectoryOpen){ToggleDirectory();return;}
  if(bExercise){SetExerciseOpen(false);return;}
 }
 if(bExercise) return;
 const bool bModal=bDirectoryOpen;
 if(!bModal&&PC->WasInputKeyJustPressed(EKeys::R))
 {
  ReplayCurrentSentence();
  return;
 }
 const bool bGamepadConfirm=PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Bottom);
 const bool bEnter=PC->WasInputKeyJustPressed(EKeys::Enter);
 if(!bModal&&!bSceneInteractionPending&&(bEnter||(!bCompleted&&Error.IsEmpty()&&bGamepadConfirm)))
 {
  if(bCompleted) ContinueFromCompletion();
  else if(bSceneInteractionDone&&!bSceneInteractionAcknowledged) HandleWorldAction(FWordQuestArticleRoute::AcknowledgeSceneAction);
  else if(Error.IsEmpty()) Advance();
  else ToggleDirectory();
  return;
 }
 FVector Start=PC->PlayerCameraManager->GetCameraLocation(),Direction=PC->PlayerCameraManager->GetCameraRotation().Vector();
 float TouchX=0,TouchY=0;bool TouchDown=false;PC->GetInputTouchState(ETouchIndex::Touch1,TouchX,TouchY,TouchDown);
 if(TouchDown)
 {
  PC->DeprojectScreenPositionToWorld(TouchX,TouchY,Start,Direction);
 }
 else if(bModal)
 {
  float MouseX=0,MouseY=0;
  if(PC->GetMousePosition(MouseX,MouseY)) PC->DeprojectScreenPositionToWorld(MouseX,MouseY,Start,Direction);
 }
 FHitResult Hit;FCollisionQueryParams Query(SCENE_QUERY_STAT(MemoryGaze),true);if(PC->GetPawn())Query.AddIgnoredActor(PC->GetPawn());GetWorld()->LineTraceSingleByChannel(Hit,Start,Start+Direction*1500,ECC_Visibility,Query);
 auto* Fragment=Cast<AWordQuestMemoryFragment>(Hit.GetActor());
 const bool Press=PC->WasInputKeyJustPressed(EKeys::LeftMouseButton)||(TouchDown&&!bTouchWasDown)||bGamepadConfirm
  ||(bEnter&&bSceneInteractionPending&&Fragment&&Fragment->ActorHasTag(TEXT("memory_scene_interaction")));
 if(Fragment&&Fragment->ActorHasTag(TEXT("memory_sentence")))ReadingGaze+=Real;else ReadingGaze=FMath::Max(0.f,ReadingGaze-Real*.5f);
 if(PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right)||PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Down))FocusedFragment=(FocusedFragment+1)%FMath::Max(1,Fragments.Num());
 if(PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Left)||PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Up))FocusedFragment=(FocusedFragment+FMath::Max(1,Fragments.Num())-1)%FMath::Max(1,Fragments.Num());
 if(bGamepadConfirm&&Fragments.IsValidIndex(FocusedFragment))Fragment=Fragments[FocusedFragment];
 if(Press&&Fragment)
 {
  if(Fragment->IsInput())
  {
   bEditingWorldText=true;
   Fragment->FocusInput();
  }
  else if(Fragment->GetAction()!=MIN_int32) UI->HandleAction(Fragment->GetAction());
  if(bTravelRequested||bDirectoryOpen){bTouchWasDown=TouchDown;return;}
 }
 if(bDirectoryOpen||IsExerciseOpen()||bCompleted||!Error.IsEmpty())
 {
  bTouchWasDown=TouchDown;
  return;
 }
 AActor* Target=Hit.GetActor();FString Word;
 if(bProbeGazeOverride){Target=GazeActor.Get();Word=GazeWord;}
 else if(Target&&Fragment&&Fragment->ActorHasTag(TEXT("memory_sentence")))
 {
  for(const FString& Candidate:Fragment->GetHighlightWords())
   if(!RememberedWords.Contains(Candidate)){Word=Candidate;break;}
 }
 if(!bProbeGazeOverride&&Target&&!Fragment)for(FName Tag:Target->Tags){FString Candidate=Tag.ToString();if(Candidate.RemoveFromStart(TEXT("word:"))){if(Candidate.StartsWith(TEXT("rw3_u"))&&Candidate.Len()>8)Candidate=Candidate.Mid(8);Candidate.ReplaceInline(TEXT("_"),TEXT(" "));Word=Candidate;break;}}
 if(Target&&Target==GazeActor.Get()&&!Word.IsEmpty())
 {
  GazeClock+=Real;if(GazeClock>=.6f&&!WordFragment)ShowWord(Target,Word);
  const bool Holding=PC->IsInputKeyDown(EKeys::LeftMouseButton)||PC->IsInputKeyDown(EKeys::Gamepad_RightTrigger)||TouchDown||bProbeHolding;
  if(GazeClock>=.6f&&Holding&&!RememberedWords.Contains(Word))
  {
   HoldClock+=Real;if(HoldClock>.65f)
   {
    RememberedWords.Add(Word);WordPulse=.55f;PersistRememberedWord(Word);
    auto* Tone=NewObject<USoundWaveProcedural>(this);Tone->SetSampleRate(48000);Tone->NumChannels=1;Tone->Duration=.18f;TArray<int16> Samples;Samples.SetNum(8640);
    for(int32 I=0;I<Samples.Num();I++){float T=float(I)/48000,Envelope=FMath::Square(FMath::Sin(PI*I/Samples.Num()));Samples[I]=int16(32767*.018f*Envelope*(FMath::Sin(2*PI*420*T)+.3f*FMath::Sin(2*PI*840*T)));}Tone->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()),Samples.Num()*sizeof(int16));UGameplayStatics::PlaySoundAtLocation(this,Tone,Target->GetActorLocation(),.45f);
   }
  }
  else HoldClock=0;
 }
 else
 {
  ClearWordFocus();
  GazeActor=Target;
  GazeWord=Word;
 }
 if(WordPulse>0){WordPulse=FMath::Max(0.f,WordPulse-Real);if(WordFragment)WordFragment->SetActorScale3D(FVector(1+.05f*FMath::Sin(WordPulse/.55f*PI)));}
 bTouchWasDown=TouchDown;
}
bool UWordQuestMemoryDirector::IsExerciseOpen() const
{
 return UI&&UI->IsExercise()&&!bExerciseSuspended;
}
void UWordQuestMemoryDirector::SetExerciseOpen(bool bOpen)
{
 if(!UI||!UI->IsExercise()||bDirectoryOpen) return;
 bExerciseSuspended=!bOpen;
 UGameplayStatics::SetGamePaused(this,bOpen);
 SetLearningInputMode(bOpen);
 if(Grade)
 {
  Grade->Settings.bOverride_ColorSaturation=bOpen;
  Grade->Settings.ColorSaturation=FVector4(.12,.12,.12,1);
 }
 RebuildWorldFragments();
 UE_LOG(LogTemp,Display,TEXT("练习状态：%s"),bOpen?TEXT("作答中，Esc 可暂离"):TEXT("已暂离，Enter 继续原题"));
}
void UWordQuestMemoryDirector::SetLearningInputMode(bool bUseCursor)
{
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC) return;
 PC->bShowMouseCursor=bUseCursor;
 if(bUseCursor)
 {
  FInputModeGameAndUI Mode;
  Mode.SetHideCursorDuringCapture(false);
  Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
  PC->SetInputMode(Mode);
 }
 else
 {
  FInputModeGameOnly Mode;
  Mode.SetConsumeCaptureMouseDown(false);
  PC->SetInputMode(Mode);
 }
}
void UWordQuestMemoryDirector::ToggleDirectory()
{
 if(bTransition||bTravelRequested) return;
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC||!PC->PlayerCameraManager) return;
 bEditingWorldText=false;
 bDirectoryOpen=!bDirectoryOpen;
 Narration.SetPaused(bDirectoryOpen);
 TravelMessage.Reset();
 const bool bLearningOverlay=bDirectoryOpen||IsExerciseOpen();
 UGameplayStatics::SetGamePaused(this,bLearningOverlay);
 SetLearningInputMode(bLearningOverlay);
 if(!bDirectoryOpen){RebuildWorldFragments();return;}
 RebuildDirectory();
}
void UWordQuestMemoryDirector::RebuildDirectory()
{
 if(UI) UI->SetExercisePresentation(false,false);
 auto* PC=UGameplayStatics::GetPlayerController(this,0);
 if(!PC||!PC->PlayerCameraManager) return;
 const int32 Selection=FocusedFragment;
 ClearWorldFragments(false);
 const FVector Eye=PC->PlayerCameraManager->GetCameraLocation();const FRotator View=PC->PlayerCameraManager->GetCameraRotation();const FVector Right=FRotationMatrix(View).GetUnitAxis(EAxis::Y),Up=FRotationMatrix(View).GetUnitAxis(EAxis::Z),Center=Eye+View.Vector()*240;
 for(int32 Index=0;Index<FWordQuestArticleRoute::ArticleCount;++Index)
 {
  const FWordQuestArticleRoute Route(Index);
  const bool bAvailable=Route.IsAvailable();
  const FVector Position=Center+Right*((Route.GetSectionIndex()-1)*85.f)+Up*(75-(Route.GetUnit()-1)*26.f);
  if(auto* Fragment=GetWorld()->SpawnActor<AWordQuestMemoryFragment>(Position,(Eye-Position).Rotation()))
  {
   const FString Label=bAvailable?Route.GetLabel():Route.GetLabel()+TEXT(" / Map pending");
   const int32 Action=bAvailable?Route.GetDirectoryAction():MIN_int32;
   Fragment->Setup(UI,{Label,Action,22,false},false,FVector2D(1000,200));
   Fragments.Add(Fragment);
  }
 }
 if(Fragments.IsValidIndex(Selection)) FocusedFragment=Selection;
 if(!TravelMessage.IsEmpty())
 {
  const FVector Position=Center-Up*90.f;
  if(auto* Fragment=GetWorld()->SpawnActor<AWordQuestMemoryFragment>(Position,(Eye-Position).Rotation()))
  {
   Fragment->Setup(UI,{TravelMessage,MIN_int32,22,false},false,FVector2D(1350,200));
   Fragments.Add(Fragment);
  }
 }
}
void UWordQuestMemoryDirector::HandleTravelFailure(UWorld* FailedWorld, ETravelFailure::Type FailureType, const FString& Reason)
{
 if(bTravelRequested&&FailedWorld&&FailedWorld==GetWorld()&&FailureType==ETravelFailure::ClientTravelFailure)
  RestoreArticleNavigation(Reason);
}
void UWordQuestMemoryDirector::RestoreArticleNavigation(const FString& Reason)
{
 bTravelRequested=false;
 TravelMessage=TEXT("篇章无法加载，请重试或选择其他篇章。");
 UE_LOG(LogTemp,Error,TEXT("教材篇章跳转失败：%s"),*Reason);
 if(bDirectoryOpen)
 {
  UGameplayStatics::SetGamePaused(this,true);
  RebuildDirectory();
 }
 else
 {
  RebuildWorldFragments();
 }
}
void UWordQuestMemoryDirector::HandleWorldAction(int32 Action)
{
 if(!UI||bTravelRequested) return;
 if(Action==FWordQuestArticleRoute::SuspendExerciseAction&&IsExerciseOpen()&&!bDirectoryOpen)
 {
  SetExerciseOpen(false);
  return;
 }
 if(Action==FWordQuestArticleRoute::SceneInteractionAction&&bSceneInteractionPending&&!bDirectoryOpen)
 {
  bSceneInteractionPending=false;
  bSceneInteractionDone=true;
  SetMessage(SceneInteractionResult);
  return;
 }
 if(Action==FWordQuestArticleRoute::AcknowledgeSceneAction&&bSceneInteractionDone&&!bSceneInteractionAcknowledged&&!bDirectoryOpen)
 {
  bSceneInteractionAcknowledged=true;
  FinishScene();
  return;
 }
 if(Action==FWordQuestArticleRoute::ReturnTo2090Action&&CanReturnTo2090()&&!bTravelRequested&&!bDirectoryOpen)
 {
  if(!FPackageName::DoesPackageExist(FWordQuestArticleRoute::OpeningMap))
  {
   RestoreArticleNavigation(TEXT("2090 公寓地图不可用"));
   return;
  }
  bTravelRequested=true;
  UGameplayStatics::OpenLevel(this,FName(FWordQuestArticleRoute::OpeningMap),true,FWordQuestArticleRoute::EpilogueOption);
  return;
 }
 if(Action==-30&&bTransition){TransitionClock=3;return;}
 if(Action==FWordQuestArticleRoute::OpenDirectoryAction){ToggleDirectory();return;}
 if(Action<FWordQuestArticleRoute::DirectoryActionBase||bTravelRequested||bTransition) return;
 const FWordQuestArticleRoute Route(Action-FWordQuestArticleRoute::DirectoryActionBase);
 if(!bDirectoryOpen&&(!bCompleted||Action!=ArticleRoute.Next().GetDirectoryAction())) return;
 if(!Route.IsValid()) return;
 TravelMessage.Reset();
 bTravelRequested=true;
 if(!Route.Open(this))
  RestoreArticleNavigation(FString::Printf(TEXT("地图不可用 %s"),*Route.GetPackageName()));
}
