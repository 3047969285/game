#include "WordQuestRenderDiagnostics.h"
#include "TextureResource.h"
#include "RHI.h"
#include "Components/SceneCaptureComponent2D.h"
#include "RenderUtils.h"
#include "HAL/IConsoleManager.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Containers/Ticker.h"
#include "ImageUtils.h"
#include "RenderingThread.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "SceneView.h"
#include "Engine/LocalPlayer.h"
#include "Engine/GameViewportClient.h"
#include "Slate/SceneViewport.h"
bool UWordQuestRenderDiagnostics::SetTestViewportSize(UObject* Context,int32 Width,int32 Height)
{
#if WITH_EDITOR
 auto* PC=UGameplayStatics::GetPlayerController(Context,0);auto* Player=PC?PC->GetLocalPlayer():nullptr;
 auto* Client=Player?Player->ViewportClient.Get():nullptr;auto* Viewport=Client?Client->GetGameViewport():nullptr;
 if(!Viewport||Width<320||Height<240||Width>3840||Height>2160)return false;
 Viewport->SetFixedViewportSize(uint32(Width),uint32(Height));return true;
#else
 return false;
#endif
}
TMap<FString,float> UWordQuestRenderDiagnostics::ViewExposure(UObject* Context)
{
 TMap<FString,float> Result;Result.Add(TEXT("available"),0.f);
 auto* PC=UGameplayStatics::GetPlayerController(Context,0);auto* Player=PC?PC->GetLocalPlayer():nullptr;
 auto* Viewport=Player?Player->ViewportClient.Get():nullptr;auto* World=Context?Context->GetWorld():nullptr;
 if(!Viewport||!Viewport->Viewport||!World)return Result;
 FSceneViewFamilyContext Family(FSceneViewFamily::ConstructionValues(Viewport->Viewport,World->Scene,Viewport->EngineShowFlags).SetRealtimeUpdate(true));
 FVector Position;FRotator Rotation;auto* View=Player->CalcSceneView(&Family,Position,Rotation,Viewport->Viewport);
 if(!View)return Result;
 const float Exposure=View->GetLastEyeAdaptationExposure();
 Result.Add(TEXT("available"),Exposure>0.f?1.f:0.f);Result.Add(TEXT("exposure_scale"),Exposure);Result.Add(TEXT("average_luminance"),View->GetLastAverageSceneLuminance());
 Result.Add(TEXT("exposure_speed_up"),View->FinalPostProcessSettings.AutoExposureSpeedUp);
 Result.Add(TEXT("exposure_speed_down"),View->FinalPostProcessSettings.AutoExposureSpeedDown);
 Result.Add(TEXT("exposure_bias"),View->FinalPostProcessSettings.AutoExposureBias);
 Result.Add(TEXT("exposure_physical_camera"),View->FinalPostProcessSettings.AutoExposureApplyPhysicalCameraExposure?1.f:0.f);
 Result.Add(TEXT("exposure_method"),static_cast<float>(View->FinalPostProcessSettings.AutoExposureMethod));
 return Result;
}

void UWordQuestRenderDiagnostics::ConfigureAdaptiveExposure(APostProcessVolume* Volume)
{
 if(!IsValid(Volume))return;
 auto& Settings=Volume->Settings;
 Settings.bOverride_AutoExposureMethod=true;
 Settings.AutoExposureMethod=EAutoExposureMethod::AEM_Histogram;
 Settings.bOverride_AutoExposureApplyPhysicalCameraExposure=true;
 Settings.AutoExposureApplyPhysicalCameraExposure=true;
 // Speed is owned by the active camera; this volume must not pin adaptation.
 Settings.bOverride_AutoExposureSpeedUp=false;
 Settings.bOverride_AutoExposureSpeedDown=false;
}

TMap<FString,FString> UWordQuestRenderDiagnostics::Capabilities(){
 TMap<FString,FString> R;R.Add(TEXT("GPU"),GRHIAdapterName);R.Add(TEXT("RHIHardwareRayTracing"),GRHISupportsRayTracing?TEXT("true"):TEXT("false"));R.Add(TEXT("RHIInlineRayTracing"),GRHISupportsInlineRayTracing?TEXT("true"):TEXT("false"));
 for(const TCHAR* Name:{TEXT("r.RayTracing"),TEXT("r.Lumen.HardwareRayTracing"),TEXT("r.MegaLights.Supported"),TEXT("r.MegaLights.EnableForProject"),TEXT("r.MegaLights.Allowed"),TEXT("r.MegaLights.HardwareRayTracing"),TEXT("r.DynamicGlobalIlluminationMethod"),TEXT("r.ReflectionMethod"),TEXT("r.Shadow.Virtual.Enable")}){auto* V=IConsoleManager::Get().FindConsoleVariable(Name);R.Add(Name,V?V->GetString():TEXT("unavailable"));}return R;
}

void UWordQuestRenderDiagnostics::ConfigureCapture(USceneCaptureComponent2D* C){if(C){C->ShowFlags.SetAntiAliasing(true);C->ShowFlags.SetTemporalAA(true);C->bAlwaysPersistRenderingState=true;}}

bool UWordQuestRenderDiagnostics::InjectNavigationKey(UObject* Context,FName Name,bool Pressed,float Amount)
{
#if WITH_EDITOR
 auto* PC=UGameplayStatics::GetPlayerController(Context,0);if(!PC)return false;
 const FString Key=Name.ToString();const bool Axis=Key==TEXT("MouseX")||Key==TEXT("MouseY");
 if(!Axis&&Key!=TEXT("W")&&Key!=TEXT("A")&&Key!=TEXT("S")&&Key!=TEXT("D")&&Key!=TEXT("C")&&Key!=TEXT("LeftControl")&&Key!=TEXT("Escape")&&Key!=TEXT("Enter")&&Key!=TEXT("P"))return false;
 PC->InputKey(FInputKeyParams(FKey(Name),Axis?IE_Axis:(Pressed?IE_Pressed:IE_Released),double(Amount)));return true;
#else
 return false;
#endif
}

bool UWordQuestRenderDiagnostics::RequestWorldCapture(UObject* WorldContext,int32 Width,int32 Height,const FString& AbsolutePath)
{
 UWorld* World=WorldContext?WorldContext->GetWorld():nullptr;
 auto* PC=World?UGameplayStatics::GetPlayerController(World,0):nullptr;
 FString Path=FPaths::ConvertRelativePathToFull(AbsolutePath);FPaths::CollapseRelativeDirectories(Path);
 const FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
 if(!World||!PC||Width<64||Height<64||Width>4096||Height>4096||
    !Path.StartsWith(Root+TEXT("Saved/"))||!Path.EndsWith(TEXT(".png")))return false;
 FVector Location;FRotator Rotation;PC->GetPlayerViewPoint(Location,Rotation);
 FActorSpawnParameters Params;Params.ObjectFlags|=RF_Transient;Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
 auto* Actor=World->SpawnActor<ASceneCapture2D>(Location,Rotation,Params);if(!Actor)return false;
 auto* Capture=Actor->GetCaptureComponent2D();auto* Target=NewObject<UTextureRenderTarget2D>(Actor);
 // SceneCapture is not owned by the player, so owner-only visibility does not
 // hide the first-person body's head as it does in the real player viewport.
 // Hide that body actor explicitly in diagnostic captures to avoid a false
 // close-range ghost silhouette in screenshot evidence.
 for(TActorIterator<AActor> It(World);It;++It)
  if(It->ActorHasTag(TEXT("first_person_body")))Capture->HiddenActors.Add(*It);
 Target->RenderTargetFormat=ETextureRenderTargetFormat::RTF_RGBA8;Target->ClearColor=FLinearColor::Transparent;
 Target->InitAutoFormat(Width,Height);Target->UpdateResourceImmediate(true);
 Capture->TextureTarget=Target;Capture->CaptureSource=ESceneCaptureSource::SCS_FinalColorLDR;
 Capture->bCaptureEveryFrame=false;Capture->bCaptureOnMovement=false;Capture->bAlwaysPersistRenderingState=true;
 if(PC->PlayerCameraManager){const auto& View=PC->PlayerCameraManager->GetCameraCacheView();Capture->FOVAngle=View.FOV;Capture->PostProcessSettings=View.PostProcessSettings;Capture->PostProcessBlendWeight=1.f;}
 Capture->PostProcessSettings.bOverride_MotionBlurAmount=true;Capture->PostProcessSettings.MotionBlurAmount=0;
 ConfigureCapture(Capture);
 const double Started=FPlatformTime::Seconds();TWeakObjectPtr<ASceneCapture2D> WeakActor=Actor;
 FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([WeakActor,Path,Width,Height,Started,Frames=0](float Delta) mutable
 {
  auto* Live=WeakActor.Get();if(!Live||!Live->GetWorld())return false;
  auto* C=Live->GetCaptureComponent2D();C->CaptureScene();++Frames;
  // 32 stable temporal samples plus >=3 seconds avoid doubling the full
  // viewport + 4K capture cost for 96 frames on the 16 GB lookdev host.
  if(Frames<32||FPlatformTime::Seconds()-Started<3.)return true;
  FlushRenderingCommands();TArray<FColor> Pixels;
  if(C->TextureTarget->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)&&Pixels.Num()==Width*Height)
  {
   // SCS_FinalColorLDR leaves alpha=0 in the RT; viewers would show evidence as blank/white, so force opaque.
   for(FColor& Pixel:Pixels)Pixel.A=255;
   TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(Width,Height,Pixels,PNG);
   IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path),true);
   if(FFileHelper::SaveArrayToFile(PNG,*Path)){UE_LOG(LogTemp,Display,TEXT("WQ_WORLD_CAPTURE_SAVED 场景截图已保存：%s，尺寸=%dx%d，采样帧数=%d"),*Path,Width,Height,Frames);}
   else{UE_LOG(LogTemp,Error,TEXT("WQ_WORLD_CAPTURE_WRITE_FAILED 场景截图写入失败：%s"),*Path);}
  }
  else{UE_LOG(LogTemp,Error,TEXT("WQ_WORLD_CAPTURE_READBACK_FAILED 场景截图读取失败：%s"),*Path);}
  Live->Destroy();return false;
 }));
 return true;
}
