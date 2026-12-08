#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "UObject/SoftObjectPtr.h"
#include "WordQuestFirstPersonCharacter.generated.h"

/** Human-sized locomotion. Authored cinematic cameras remain independent. */
UCLASS()
class WORDQUESTUE_API AWordQuestFirstPersonCharacter : public ACharacter
{
 GENERATED_BODY()
public:
 AWordQuestFirstPersonCharacter();
 virtual void BeginPlay() override;
 virtual void Tick(float Dt) override;
 virtual FVector GetPawnViewLocation() const override;
 virtual void EndPlay(const EEndPlayReason::Type Reason) override;
 UFUNCTION(BlueprintCallable) void PlaceView(FVector EyePosition,FRotator Rotation);
 void SetSceneExposureBias(float BiasEV);
 UFUNCTION(BlueprintCallable) void SetHorizontalFov(float Degrees);
 UFUNCTION(BlueprintCallable) void SetHeadBobEnabled(bool Enabled);
 UFUNCTION(BlueprintCallable) void SetCrouching(bool Enabled);
 /** Only an explicitly delivered assembled class is accepted; no source asset is changed. */
 UFUNCTION(BlueprintCallable) bool InstallFirstPersonBody(TSubclassOf<AActor> AssembledClass,FTransform FeetTransform,FName BodyComponentName,const TArray<FName>& HeadComponents);
 UFUNCTION(BlueprintCallable) void RemoveFirstPersonBody();
 UFUNCTION(BlueprintPure) FString GetFirstPersonState() const;
 UFUNCTION(BlueprintPure) FVector GetEyeWorldLocation() const;
 uint32 GetWalkingStepSerial() const { return WalkingStepSerial; }
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly) TObjectPtr<class UCineCameraComponent> EyeCamera;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Comfort") bool bHeadBobEnabled=true;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="Comfort") float StandingEyeHeight=172.f;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="Comfort") float CrouchingEyeHeight=112.f;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="Comfort",meta=(ClampMin="35.0",ClampMax="120.0",Units="cm")) float WalkingStepLengthCm=70.f;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="FirstPersonBody") FName FirstPersonHeadBone=TEXT("head");
 UPROPERTY(EditDefaultsOnly,BlueprintReadOnly,Category="FirstPersonBody") TSoftClassPtr<AActor> ProtagonistBodyClass;
 UPROPERTY(EditDefaultsOnly,BlueprintReadOnly,Category="FirstPersonBody",meta=(ClampMin="120.0",ClampMax="220.0",Units="cm")) float TargetBodyHeightCm=184.f;
private:
 void UpdateEyeLocation(float Pitch);
 UPROPERTY(Transient) TObjectPtr<AActor> FirstPersonBodyActor;
 FTransform BodyFeetTransform=FTransform::Identity;
 FString BodyState=TEXT("missing_delivered_body");
 uint32 WalkingStepSerial=0;
 float EyeHeight=172.f,StepPhase=0.f,BobZ=0.f,BobY=0.f;
};
