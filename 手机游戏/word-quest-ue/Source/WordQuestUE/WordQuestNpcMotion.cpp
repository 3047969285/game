#include "WordQuestNpcMotion.h"
#include "WordQuestFaceGaze.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

UWordQuestNpcMotion::UWordQuestNpcMotion()
{
 PrimaryComponentTick.bCanEverTick = true;
}

void UWordQuestNpcMotion::CollectMeshes()
{
 Meshes.Reset();
 if (!GetOwner()) return;
 TArray<AActor*> Actors;
 Actors.Add(GetOwner());
 TArray<AActor*> Attached;
 GetOwner()->GetAttachedActors(Attached, true, true);
 Actors.Append(Attached);
 for (AActor* Actor : Actors)
 {
  TArray<USkeletalMeshComponent*> Found;
  Actor->GetComponents(Found);
  for (USkeletalMeshComponent* Mesh : Found) if (Mesh && Mesh->GetSkeletalMeshAsset()) Meshes.AddUnique(Mesh);
 }
}

bool UWordQuestNpcMotion::Configure(const FString& Role, const FString& Scene)
{
 if (!GetOwner() || Role.IsEmpty() || Scene.IsEmpty()) return false;
 // Persona identifiers are names, not paths.
 for (TCHAR C : Role) if (!(FChar::IsAlnum(C) || C == '_')) return false;
 CurrentRole = Role; CurrentScene = Scene;
 CollectMeshes();
 NextBlink = 2.5f + float(GetTypeHash(Role) % 240) / 100.f;
 FString Json, Activity;
 const FString Path = FPaths::ProjectContentDir() / TEXT("Data/npc/personas") / (Role + TEXT(".json"));
 if (FFileHelper::LoadFileToString(Json, *Path))
 {
  TSharedPtr<FJsonObject> Persona;
  if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Persona) && Persona.IsValid())
  {
   const TArray<TSharedPtr<FJsonValue>>* Schedule = nullptr;
   if (Persona->TryGetArrayField(TEXT("schedule"), Schedule)) for (const auto& Item : *Schedule)
   {
    const TSharedPtr<FJsonObject> Entry = Item.IsValid() ? Item->AsObject() : nullptr;
    FString EntryScene;
    if (Entry.IsValid() && Entry->TryGetStringField(TEXT("scene"), EntryScene) && EntryScene == Scene)
    { Entry->TryGetStringField(TEXT("activity"), Activity); break; }
   }
  }
 }
 // Preserve the pose authored by scene staging at PIE start. Do not replace
 // it with a schedule pose until an explicit, blended transition is available.
 PoseName = PoseForActivity(Activity);
 InitializeAuthoredIdle();
 if (!bPoseApplied) GetOwner()->Tags.AddUnique(TEXT("needs_npc_pose_transition"));
 if (!FaceGaze.IsValid()) GetOwner()->Tags.AddUnique(TEXT("needs_npc_gaze_rig"));
 return Meshes.Num() > 0;
}

FString UWordQuestNpcMotion::PoseForActivity(const FString& Activity)
{
 const FString A = Activity.ToLower();
 const bool bSitting = A.Contains(TEXT("sit")) || A.Contains(TEXT("armchair")) || A.Contains(TEXT("sofa"));
 if (A.Contains(TEXT("phone"))) return bSitting ? TEXT("sit_phone") : TEXT("stand_phone");
 if (A.Contains(TEXT("book")) || A.Contains(TEXT("read"))) return bSitting ? TEXT("sit_read") : TEXT("stand");
 if (A.Contains(TEXT("laptop"))) return bSitting ? TEXT("sit_laptop") : TEXT("stand");
 if (A.Contains(TEXT("tablet"))) return bSitting ? TEXT("sit_tablet") : TEXT("stand");
 return bSitting ? TEXT("sit") : TEXT("stand");
}

void UWordQuestNpcMotion::InitializeAuthoredIdle()
{
 for (USkeletalMeshComponent* Mesh : IdleMeshes)
  if (IsValid(Mesh)) Mesh->RemoveTickPrerequisiteComponent(this);
 IdleMeshes.Reset();
 FaceGaze.Reset();
 IdleSequence = nullptr;
 bPoseApplied = false;
 const FName SetTag(*(TEXT("set:") + CurrentScene));
 USkeletalMeshComponent* PoseBody = nullptr;
 for (USkeletalMeshComponent* Mesh : Meshes)
 {
  if (!Mesh || Mesh->LeaderPoseComponent.IsValid() || Mesh->GetBoneIndex(TEXT("pelvis")) == INDEX_NONE
      || Mesh->GetBoneIndex(TEXT("FACIAL_L_Eye")) != INDEX_NONE) continue;
  auto* Instance = Mesh->GetSingleNodeInstance();
  auto* Sequence = Instance ? Cast<UAnimSequence>(Instance->GetAnimationAsset()) : nullptr;
  if (!Sequence || !Sequence->GetPathName().StartsWith(TEXT("/Game/Memory/Characters/Poses/A_MH_")) || Sequence->GetPlayLength() < 2.f) continue;
  PoseBody = Mesh;
  IdleSequence = Sequence;
  IdleTime = Instance->GetCurrentTime();
  break;
 }
 if (!IdleSequence) return;
 IdleRate = .85f + float(GetTypeHash(CurrentRole) % 11) / 100.f;
 if (IdleSequence->GetFName() == TEXT("A_MH_sit_read_book"))
 {
  USkeletalMeshComponent* Body = nullptr;
  for (USkeletalMeshComponent* Mesh : Meshes)
   if (Mesh && Mesh->GetFName() == TEXT("Body") && Mesh->GetBoneIndex(TEXT("hand_r")) != INDEX_NONE)
   { Body = Mesh; break; }
  if (Body)
   for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    if (It->ActorHasTag(SetTag) && It->ActorHasTag(TEXT("prop_visual:held_book")))
    {
     HeldBook = *It;
     if (auto* Root = It->GetRootComponent()) Root->SetMobility(EComponentMobility::Movable);

     ReadingBody = Body;
     BookPoseHandle = Body->RegisterOnBoneTransformsFinalizedDelegate(
      FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &UWordQuestNpcMotion::UpdateHeldBook));
     UpdateHeldBook();

     break;
    }
 }
 if (IdleSequence->GetName().StartsWith(TEXT("A_MH_sit_chess_")))
  for (TActorIterator<AActor> It(GetWorld()); It; ++It)
   if (It->ActorHasTag(SetTag) && It->ActorHasTag(TEXT("kit:chess_set")))
   { ChessBoard = *It; break; }
 for (USkeletalMeshComponent* Mesh : Meshes)
 {
  if (!Mesh) continue;
  auto* Leader = Cast<USkeletalMeshComponent>(Mesh->LeaderPoseComponent.Get());
  const bool bSnapshot = Leader && Mesh->GetOwner()->ActorHasTag(TEXT("memory_face"))
   && Leader->GetSingleNodeInstance() && Leader->GetSingleNodeInstance()->GetAnimationAsset() == IdleSequence;
  if (Mesh->LeaderPoseComponent.IsValid() && !bSnapshot) continue;
  auto* Instance = Mesh->GetSingleNodeInstance();
  if (!bSnapshot && (!Instance || Instance->GetAnimationAsset() != IdleSequence)) continue;
  if (Instance) Instance->SetPlaying(false);
  if (Mesh->GetBoneIndex(TEXT("FACIAL_L_Eye")) != INDEX_NONE && Mesh->GetBoneIndex(TEXT("FACIAL_R_Eye")) != INDEX_NONE)
  {
   if (bSnapshot) Mesh->SetLeaderPoseComponent(nullptr);
   auto* PoseSource = bSnapshot ? Leader : PoseBody;
   Mesh->AddTickPrerequisiteComponent(PoseSource);
   if (!bSnapshot) PoseSource->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
   Mesh->SetAnimInstanceClass(UWordQuestFaceGaze::StaticClass());
   if (auto* Eyes = Cast<UWordQuestFaceGaze>(Mesh->GetAnimInstance()))
   {
    Eyes->Sequence = IdleSequence;
    Eyes->BodySource = PoseSource;
    Eyes->bShareLocalPose = bSnapshot;
    Mesh->SetDisablePostProcessBlueprint(true);
    if (HeldBook.IsValid() || ChessBoard.IsValid()) Mesh->SetForcedLOD(1);

    Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPose;
    Mesh->bEnableUpdateRateOptimizations = false;

    Eyes->Time = IdleTime;
    FaceGaze = Eyes;
   }
  }
  Mesh->AddTickPrerequisiteComponent(this);
  IdleMeshes.Add(Mesh);
 }
 bPoseApplied = !IdleMeshes.IsEmpty();
}

void UWordQuestNpcMotion::UpdateAuthoredIdle(float DeltaTime)
{
 if (!IdleSequence) return;
 IdleTime = FMath::Fmod(IdleTime + DeltaTime * IdleRate, IdleSequence->GetPlayLength());
 if (auto* Eyes = FaceGaze.Get())
 {
  Eyes->Time = IdleTime;
  const AActor* Prop = HeldBook.IsValid() ? HeldBook.Get() : ChessBoard.Get();
  const bool bPropLook = Prop && IdleTime > 1.55f && IdleTime < 5.05f;
  Eyes->Weight = FMath::FInterpTo(Eyes->Weight, (bGazeActive || bPropLook) ? 1.f : 0.f, DeltaTime, 5.f);
  if (bGazeActive || bPropLook)
  {
   const FVector Target = bGazeActive ? GazeTarget : Prop->GetActorLocation();
   Eyes->Target = bHadTarget ? FMath::VInterpTo(Eyes->Target, Target, DeltaTime, 12.f) : Target;
  }
  bHadTarget = bGazeActive || bPropLook || Eyes->Weight > .01f;
 }
 // The body and independently evaluated face sample the same frame before
 // skeletal evaluation. Leader-pose parts follow the body automatically.
 for (USkeletalMeshComponent* Mesh : IdleMeshes)
  if (auto* Instance = IsValid(Mesh) ? Mesh->GetSingleNodeInstance() : nullptr;
      Instance && Instance->GetAnimationAsset() == IdleSequence)
   Instance->SetPosition(IdleTime, false);
}

void UWordQuestNpcMotion::UpdateHeldBook()
{
 auto* Book = HeldBook.Get();
 auto* Body = ReadingBody.Get();
 if (!Book || !Body || GetOwner()->IsHidden()) return;

 // Estimate the supporting pads from the terminal phalanges, beyond the last joint.
 const auto Pad = [Body](FName Middle, FName Distal)
 {
  const FVector TipJoint = Body->GetSocketLocation(Distal);
  return TipJoint + (TipJoint - Body->GetSocketLocation(Middle)) * .65;
 };
 const FVector Left = Pad(TEXT("middle_02_l"), TEXT("middle_03_l"));
 const FVector Right = Pad(TEXT("middle_02_r"), TEXT("middle_03_r"));
 const FVector Mid = (Left + Right) * .5;
 const FVector Across = (Left - Right).GetSafeNormal();
 const FVector Ahead = FVector::VectorPlaneProject(
  (Mid - Body->GetSocketLocation(TEXT("pelvis"))).GetSafeNormal2D(), Across).GetSafeNormal();
 if (Across.IsNearlyZero() || Ahead.IsNearlyZero()) return;
 const FVector Depth = Ahead * FMath::Cos(FMath::DegreesToRadians(25.)) +
  FVector::UpVector * FMath::Sin(FMath::DegreesToRadians(25.));
 const FMatrix Grip = FRotationMatrix::MakeFromXY(Across, Depth);
 // Contact points along the cover edge nearest the reader, on its underside.
 const FVector LeftContact(12., -10.5, -1.86);
 const FVector RightContact(-12., -10.5, -1.86);
 const double Scale = FMath::Clamp((Left - Right).Length() / (LeftContact - RightContact).Length(), .85, 1.25);
 const FVector Centre = Mid - Grip.TransformVector((LeftContact + RightContact) * (.5 * Scale));
 Book->SetActorTransform(FTransform(Grip.ToQuat(), Centre, FVector(Scale)), false, nullptr, ETeleportType::TeleportPhysics);
}

bool UWordQuestNpcMotion::SetMorph(FName Name, float Value)
{
 bool bFound = false;
 for (USkeletalMeshComponent* Mesh : Meshes)
 {
  if (Mesh && Mesh->GetSkeletalMeshAsset() && Mesh->GetSkeletalMeshAsset()->FindMorphTarget(Name))
  { Mesh->SetMorphTarget(Name, Value); bFound = true; }
 }
 return bFound;
}

void UWordQuestNpcMotion::SetGazeTarget(FVector Location) { GazeTarget = Location; bGazeActive = true; }
void UWordQuestNpcMotion::ClearGazeTarget() { bGazeActive = false; }

void UWordQuestNpcMotion::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
 Super::TickComponent(DeltaTime, TickType, TickFunction);
 if (!GetOwner() || GetOwner()->IsHidden() || DeltaTime <= 0.f) return;
 UpdateAuthoredIdle(DeltaTime);
 Clock += DeltaTime;
 if (Clock >= NextBlink && BlinkElapsed < 0.f) BlinkElapsed = 0.f;
 if (BlinkElapsed >= 0.f)
 {
  BlinkElapsed += DeltaTime;
  const float Weight = FMath::Clamp(1.f - FMath::Abs(BlinkElapsed - .09f) / .09f, 0.f, 1.f);
  bBlinkAvailable = SetMorph(TEXT("eyeBlinkLeft"), Weight) | SetMorph(TEXT("eyeBlinkRight"), Weight);
  if (BlinkElapsed >= .18f) { BlinkElapsed = -1.f; NextBlink = Clock + 3.f + float(GetTypeHash(CurrentRole + FString::FromInt(int32(Clock))) % 220) / 100.f; }
 }
 const float Breath = .5f + .5f * FMath::Sin(Clock * 1.1f);
 bBreathAvailable = SetMorph(TEXT("breath"), Breath * .12f);
 FRotator Desired = FRotator::ZeroRotator;
 const auto* Book = HeldBook.Get();
 const bool bReadingGlance = Book && IdleTime >= 2.65f && IdleTime <= 4.f;
 if (bGazeActive || bReadingGlance)
 {
  FVector Origin = GetOwner()->GetActorLocation() + FVector(0, 0, 150);
  for (USkeletalMeshComponent* Mesh : Meshes) if (Mesh && Mesh->DoesSocketExist(TEXT("head"))) { Origin = Mesh->GetSocketLocation(TEXT("head")); break; }
  const FVector Local = GetOwner()->GetActorTransform().InverseTransformVectorNoScale((bGazeActive ? GazeTarget : Book->GetActorLocation()) - Origin);
  const FRotator Aim = Local.Rotation();
  Desired.Yaw = FMath::Clamp(FRotator::NormalizeAxis(Aim.Yaw), -35.f, 35.f);
  Desired.Pitch = FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch), -20.f, 20.f);
 }
 SmoothedLook = FMath::RInterpTo(SmoothedLook, Desired, DeltaTime, 4.f);
 const float H = SmoothedLook.Yaw / 35.f, V = SmoothedLook.Pitch / 20.f;
 bool bEyes = false;
 bEyes |= SetMorph(TEXT("eyeLookOutLeft"), FMath::Max(0.f, H));
 bEyes |= SetMorph(TEXT("eyeLookInLeft"), FMath::Max(0.f, -H));
 bEyes |= SetMorph(TEXT("eyeLookInRight"), FMath::Max(0.f, H));
 bEyes |= SetMorph(TEXT("eyeLookOutRight"), FMath::Max(0.f, -H));
 for (FName Name : {FName(TEXT("eyeLookUpLeft")), FName(TEXT("eyeLookUpRight"))}) bEyes |= SetMorph(Name, FMath::Max(0.f, V));
 for (FName Name : {FName(TEXT("eyeLookDownLeft")), FName(TEXT("eyeLookDownRight"))}) bEyes |= SetMorph(Name, FMath::Max(0.f, -V));
 bEyeMorphAvailable = bEyes;
}

void UWordQuestNpcMotion::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
 for (USkeletalMeshComponent* Mesh : IdleMeshes)
  if (IsValid(Mesh)) Mesh->RemoveTickPrerequisiteComponent(this);
 for (FName Name : {FName(TEXT("eyeBlinkLeft")), FName(TEXT("eyeBlinkRight")), FName(TEXT("breath")), FName(TEXT("eyeLookOutLeft")), FName(TEXT("eyeLookInLeft")), FName(TEXT("eyeLookInRight")), FName(TEXT("eyeLookOutRight")), FName(TEXT("eyeLookUpLeft")), FName(TEXT("eyeLookUpRight")), FName(TEXT("eyeLookDownLeft")), FName(TEXT("eyeLookDownRight"))}) SetMorph(Name, 0.f);
 if (auto* Body = ReadingBody.Get()) Body->UnregisterOnBoneTransformsFinalizedDelegate(BookPoseHandle);
 Super::EndPlay(EndPlayReason);
}

FString UWordQuestNpcMotion::GetMotionState() const
{
 return FString::Printf(TEXT("role=%s scene=%s pose=%s pose_applied=%d blink_morph=%d breath_morph=%d eye_morph=%d bone_look=0 yaw=%.1f pitch=%.1f idle=%s idle_time=%.2f idle_tracks=%d eye_rig=%d"), *CurrentRole, *CurrentScene, *PoseName, bPoseApplied, bBlinkAvailable, bBreathAvailable, bEyeMorphAvailable, SmoothedLook.Yaw, SmoothedLook.Pitch, *GetNameSafe(IdleSequence), IdleTime, IdleMeshes.Num(), FaceGaze.IsValid());
}
