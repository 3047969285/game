#include "WordQuestFirstPersonCharacter.h"
#include "Engine/World.h"
#include "CineCameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimSequence.h"
#include "Animation/SkeletalMeshActor.h"
#include "Misc/ConfigCacheIni.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

AWordQuestFirstPersonCharacter::AWordQuestFirstPersonCharacter()
{
 PrimaryActorTick.bCanEverTick=true;
 GetCapsuleComponent()->InitCapsuleSize(28.f,92.f);
 bUseControllerRotationYaw=true;
 auto* Move=GetCharacterMovement();Move->MaxWalkSpeed=140.f;Move->MaxWalkSpeedCrouched=75.f;
 Move->MaxAcceleration=500.f;Move->BrakingDecelerationWalking=600.f;Move->GroundFriction=4.f;
 Move->MaxStepHeight=18.f;Move->SetWalkableFloorAngle(45.f);Move->GetNavAgentPropertiesRef().bCanCrouch=true;
 Move->SetCrouchedHalfHeight(56.f);Move->bOrientRotationToMovement=false;
 EyeCamera=CreateDefaultSubobject<UCineCameraComponent>(TEXT("HumanEye"));EyeCamera->SetupAttachment(GetCapsuleComponent());
 EyeCamera->bUsePawnControlRotation=true;EyeCamera->SetConstraintAspectRatio(false);
 EyeCamera->Filmback.SensorWidth=36.f;EyeCamera->Filmback.SensorHeight=20.25f;
 EyeCamera->LensSettings.MinFocalLength=12.f;EyeCamera->LensSettings.MaxFocalLength=70.f;
 EyeCamera->SetCurrentAperture(8.f);SetHorizontalFov(80.f);
 EyeCamera->FocusSettings.FocusMethod=ECameraFocusMethod::Disable;
 EyeCamera->bOverride_CustomNearClippingPlane=true;
 EyeCamera->CustomNearClippingPlane=3.f;
 auto& PP=EyeCamera->PostProcessSettings;
 PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=EAutoExposureMethod::AEM_Histogram;
 PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=true;
 PP.bOverride_AutoExposureMinBrightness=true;PP.AutoExposureMinBrightness=-2.f;
 PP.bOverride_AutoExposureMaxBrightness=true;PP.AutoExposureMaxBrightness=12.f;
 PP.bOverride_AutoExposureSpeedUp=true;PP.AutoExposureSpeedUp=1.f;
 PP.bOverride_AutoExposureSpeedDown=true;PP.AutoExposureSpeedDown=.6f;
 PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=0.f;
 PP.bOverride_MotionBlurAmount=true;PP.MotionBlurAmount=.025f;
 EyeCamera->PostProcessBlendWeight=1.f;
 EyeCamera->SetRelativeLocation(FVector(0,0,80.f));
 ProtagonistBodyClass=FSoftClassPath(TEXT("/Game/MetaHumans/v2/me2026s_v2/BP_me2026s_v2.BP_me2026s_v2_C"));
 // The delivered male v2 assembly is loaded on BeginPlay; never show a proxy torso.
 Tags.Add(TEXT("needs_first_person_body"));
}
void AWordQuestFirstPersonCharacter::BeginPlay()
{
 Super::BeginPlay();
 FString MeshPath;
 if(GConfig->GetString(TEXT("RW3.Portraits"),TEXT("PlayerMesh"),MeshPath,GGameIni))
 {
  FString MotionPath;
  float Yaw=0.f;
  GConfig->GetString(TEXT("RW3.Portraits"),TEXT("IdleMotion"),MotionPath,GGameIni);
  GConfig->GetFloat(TEXT("RW3.Portraits"),TEXT("PlayerYaw"),Yaw,GGameIni);
  auto* PlayerMesh=LoadObject<USkeletalMesh>(nullptr,*MeshPath);
  auto* Idle=LoadObject<UAnimSequence>(nullptr,*MotionPath);
  if(PlayerMesh && Idle && PlayerMesh->GetSkeleton()==Idle->GetSkeleton() && FMath::IsFinite(Yaw))
  {
   FActorSpawnParameters Params;
   Params.Owner=this;
   Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
   auto* Actor=GetWorld()->SpawnActor<ASkeletalMeshActor>(GetActorLocation(),GetActorRotation(),Params);
   if(Actor)
   {
    auto* Body=Actor->GetSkeletalMeshComponent();
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetSkeletalMeshAsset(PlayerMesh);
    if(Body->GetBoneIndex(FirstPersonHeadBone)!=INDEX_NONE)
    {
     Body->PlayAnimation(Idle,true);
     Body->HideBoneByName(FirstPersonHeadBone,EPhysBodyOp::PBO_None);
     Actor->Tags.AddUnique(TEXT("first_person_body"));
     Actor->AttachToComponent(GetCapsuleComponent(),FAttachmentTransformRules::SnapToTargetNotIncludingScale);
     FirstPersonBodyActor=Actor;
     BodyFeetTransform=FTransform(FRotator(0,Yaw,0));
     FTransform Placement=BodyFeetTransform;
     Placement.AddToTranslation(FVector(0,0,-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
     Actor->SetActorRelativeTransform(Placement);
     BodyState=TEXT("rw3_portrait_head_hidden");
     Tags.Remove(TEXT("needs_first_person_body"));
     return;
    }
    Actor->Destroy();
   }
  }
  UE_LOG(LogTemp,Warning,TEXT("RW3 player mesh or motion unavailable. Loading the assembled body."));
 }
 UClass* Class=ProtagonistBodyClass.LoadSynchronous();
 if(!Class){BodyState=TEXT("hero_blueprint_unavailable");UE_LOG(LogTemp,Error,TEXT("WQ 主角身体蓝图未找到：%s"),*ProtagonistBodyClass.ToString());return;}
 const TArray<FName> HeadComponents={TEXT("Face"),TEXT("Hair"),TEXT("Eyebrows"),TEXT("Fuzz"),TEXT("Eyelashes"),TEXT("Mustache"),TEXT("Beard")};
 if(!InstallFirstPersonBody(Class,FTransform::Identity,TEXT("Body"),HeadComponents))
  UE_LOG(LogTemp,Error,TEXT("WQ 主角身体安装失败：%s"),*BodyState);
}
void AWordQuestFirstPersonCharacter::PlaceView(FVector EyePosition,FRotator Rotation)
{
 const FVector Base=EyePosition-FVector(0,0,StandingEyeHeight-GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
 GetCharacterMovement()->StopMovementImmediately();TeleportTo(Base,FRotator(0,Rotation.Yaw,0),false,true);
 EyeHeight=StandingEyeHeight;StepPhase=0;BobZ=BobY=0;
 if(Controller)Controller->SetControlRotation(Rotation);
 UpdateEyeLocation(Rotation.Pitch);
}
void AWordQuestFirstPersonCharacter::SetSceneExposureBias(float BiasEV)
{
 EyeCamera->PostProcessSettings.AutoExposureBias = BiasEV;
}

void AWordQuestFirstPersonCharacter::SetHorizontalFov(float Degrees)
{
 const float Fov=FMath::Clamp(Degrees,65.f,100.f);
 EyeCamera->SetCurrentFocalLength(EyeCamera->Filmback.SensorWidth/(2.f*FMath::Tan(FMath::DegreesToRadians(Fov*.5f))));
}
void AWordQuestFirstPersonCharacter::SetHeadBobEnabled(bool Enabled){bHeadBobEnabled=Enabled;}
void AWordQuestFirstPersonCharacter::SetCrouching(bool Enabled){if(Enabled)Crouch();else UnCrouch();}
FVector AWordQuestFirstPersonCharacter::GetPawnViewLocation() const
{
 return EyeCamera ? EyeCamera->GetComponentLocation() : Super::GetPawnViewLocation();
}
FVector AWordQuestFirstPersonCharacter::GetEyeWorldLocation()const{return GetPawnViewLocation();}
void AWordQuestFirstPersonCharacter::UpdateEyeLocation(float Pitch)
{
 constexpr double NeckToEyeCm = 18.0;
 const double DownAngle = FMath::DegreesToRadians(FMath::Clamp(-FRotator::NormalizeAxis(Pitch),0.f,75.f));
 const FVector Neutral(0,BobY,EyeHeight-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+BobZ);
 const FVector Lean(NeckToEyeCm*FMath::Sin(DownAngle),0,NeckToEyeCm*(FMath::Cos(DownAngle)-1.0));
 const FVector Desired=Neutral+Lean;
 // Sweep outward from within the capsule, including when the player looks straight ahead.
 const FVector Pivot(0,0,Neutral.Z-NeckToEyeCm);
 const auto* Capsule=GetCapsuleComponent();
 const FTransform CapsuleTransform=Capsule->GetComponentTransform();
 const FVector Start=CapsuleTransform.TransformPosition(Pivot);
 const FVector End=CapsuleTransform.TransformPosition(Desired);
 const FCollisionShape EyeClearance=FCollisionShape::MakeSphere(8.f);
 FCollisionQueryParams Query(SCENE_QUERY_STAT(FirstPersonHeadClearance),false,this);
 if(IsValid(FirstPersonBodyActor)) Query.AddIgnoredActor(FirstPersonBodyActor);

 FHitResult CameraHit,BodyHit;
 double Travel=1.0;
 if(GetWorld()->SweepSingleByChannel(CameraHit,Start,End,FQuat::Identity,ECC_Camera,EyeClearance,Query))
  Travel=CameraHit.Time;
 if(GetWorld()->SweepSingleByProfile(BodyHit,Start,End,FQuat::Identity,Capsule->GetCollisionProfileName(),EyeClearance,Query))
  Travel=FMath::Min(Travel,static_cast<double>(BodyHit.Time));
 EyeCamera->SetRelativeLocation(FMath::Lerp(Pivot,Desired,Travel));
}
void AWordQuestFirstPersonCharacter::Tick(float Dt)
{
 Super::Tick(Dt);if(!Controller||UGameplayStatics::IsGamePaused(this))return;
 const float Speed=GetVelocity().Size2D();
 const bool bGrounded=GetCharacterMovement()->IsMovingOnGround();
 const float Amount=bHeadBobEnabled&&bGrounded?FMath::Clamp(Speed/140.f,0.f,1.f):0.f;
 // One vertical bob cycle represents one step; integrate actual travel distance so
 // acceleration, turns and collision response cannot desynchronise the gait.
 if(bGrounded&&Speed>11.2f&&WalkingStepLengthCm>0.f)
 {
  const double Cycle=2.0*UE_PI;
  const double NextPhase=StepPhase+Speed*Dt/WalkingStepLengthCm*Cycle;
  WalkingStepSerial+=FMath::FloorToInt(NextPhase/Cycle)-FMath::FloorToInt(StepPhase/Cycle);
  StepPhase=FMath::Fmod(NextPhase,2.0*Cycle);
 }
 const float K=1.f-FMath::Exp(-12.f*Dt);
 BobZ=FMath::Lerp(BobZ,FMath::Sin(StepPhase)*.55f*Amount,K);
 BobY=FMath::Lerp(BobY,FMath::Sin(StepPhase*.5f)*.25f*Amount,K);
 EyeHeight=FMath::Lerp(EyeHeight,bIsCrouched?CrouchingEyeHeight:StandingEyeHeight,1.f-FMath::Exp(-8.f*Dt));
 UpdateEyeLocation(Controller->GetControlRotation().Pitch);
 if(IsValid(FirstPersonBodyActor))
 {
  FTransform Placement=BodyFeetTransform;
  Placement.AddToTranslation(FVector(0,0,-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
  FirstPersonBodyActor->SetActorRelativeTransform(Placement);
 }

}
void AWordQuestFirstPersonCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
 RemoveFirstPersonBody();Super::EndPlay(Reason);
}
bool AWordQuestFirstPersonCharacter::InstallFirstPersonBody(TSubclassOf<AActor> Class,FTransform FeetTransform,FName BodyName,const TArray<FName>& HeadNames)
{
 if(!GetWorld()||!Class||Class->IsChildOf(ACharacter::StaticClass())||BodyName.IsNone()||FeetTransform.ContainsNaN()||!FMath::IsFinite(TargetBodyHeightCm)||TargetBodyHeightCm<120.f||TargetBodyHeightCm>220.f)return false;
 FActorSpawnParameters Params;Params.Owner=this;Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
 AActor* Delivered=GetWorld()->SpawnActor<AActor>(Class,FVector::ZeroVector,FRotator::ZeroRotator,Params);
 if(!Delivered)return false;
 TArray<UPrimitiveComponent*> Primitives;Delivered->GetComponents(Primitives);
 USkeletalMeshComponent* Body=nullptr;
 for(auto* Component:Primitives)if(Component->GetFName()==BodyName)Body=Cast<USkeletalMeshComponent>(Component);
 if(!Body||!Body->GetSkeletalMeshAsset()||Body->GetBoneIndex(FirstPersonHeadBone)<0||(Primitives.Num()>1&&HeadNames.IsEmpty()))
 {Delivered->Destroy();BodyState=TEXT("invalid_delivery_contract");return false;}
 for(FName Name:HeadNames)
 {
  bool Found=false;for(auto* Component:Primitives)if(Component->GetFName()==Name&&Component!=Body){Found=true;break;}
  if(!Found){Delivered->Destroy();BodyState=TEXT("missing_named_head_component");return false;}
 }
 const FBox Bounds=Delivered->GetComponentsBoundingBox(false,true);
 const float SourceHeight=Bounds.GetSize().Z;
 if(!Bounds.IsValid||!FMath::IsFinite(SourceHeight)||SourceHeight<=KINDA_SMALL_NUMBER)
 {Delivered->Destroy();BodyState=TEXT("invalid_assembled_body_bounds");return false;}
 const float HeightScale=TargetBodyHeightCm/SourceHeight;
 // All changes below affect only this spawned instance, never the author mesh/BP.
 for(auto* Component:Primitives)
 {
  Component->SetSimulatePhysics(false);Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  if(HeadNames.Contains(Component->GetFName())){Component->SetOwnerNoSee(true);Component->SetCastHiddenShadow(true);}
 }
 Body->HideBoneByName(FirstPersonHeadBone,EPhysBodyOp::PBO_None);
 Delivered->AttachToComponent(GetCapsuleComponent(),FAttachmentTransformRules::SnapToTargetNotIncludingScale);
 Delivered->Tags.AddUnique(TEXT("first_person_body"));
 RemoveFirstPersonBody();FirstPersonBodyActor=Delivered;BodyFeetTransform=FeetTransform;
 BodyFeetTransform=FeetTransform;BodyFeetTransform.SetScale3D(FVector(HeightScale));
 BodyFeetTransform.AddToTranslation(FVector(0,0,-Bounds.Min.Z*HeightScale));
 FTransform Placement=BodyFeetTransform;Placement.AddToTranslation(FVector(0,0,-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
 Delivered->SetActorRelativeTransform(Placement);
 BodyState=FString::Printf(TEXT("assembled_head_hidden_parts_%d_height_%.0fcm_motion_unverified"),HeadNames.Num(),TargetBodyHeightCm);
 Tags.Remove(TEXT("needs_first_person_body"));return true;
}
void AWordQuestFirstPersonCharacter::RemoveFirstPersonBody()
{
 if(IsValid(FirstPersonBodyActor))FirstPersonBodyActor->Destroy();FirstPersonBodyActor=nullptr;
 BodyState=TEXT("missing_delivered_body");Tags.AddUnique(TEXT("needs_first_person_body"));
}
FString AWordQuestFirstPersonCharacter::GetFirstPersonState()const
{
 const auto* M=GetCharacterMovement();
 const float Speed=GetVelocity().Size2D();
 const float StepHz=GetCharacterMovement()->IsMovingOnGround()&&WalkingStepLengthCm>0.f?Speed/WalkingStepLengthCm:0.f;
 return FString::Printf(TEXT("eye_cm=%.2f fov=%.2f focal_mm=%.2f aperture=%.1f speed_cm_s=%.2f capsule_half_cm=%.1f step_cm=%.1f slope_deg=%.1f crouched=%d bob_z_cm=%.3f bob_y_cm=%.3f step_hz=%.2f step_length_cm=%.1f step_phase_rad=%.3f exposure_up=1.0 exposure_down=0.6 body_ready=%d body_state=%s"),EyeHeight,EyeCamera->GetHorizontalFieldOfView(),EyeCamera->CurrentFocalLength,EyeCamera->CurrentAperture,Speed,GetCapsuleComponent()->GetScaledCapsuleHalfHeight(),M->MaxStepHeight,M->GetWalkableFloorAngle(),bIsCrouched,BobZ,BobY,StepHz,WalkingStepLengthCm,StepPhase,IsValid(FirstPersonBodyActor),*BodyState);
}
