#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "WordQuestNpcMotion.generated.h"

class USkeletalMeshComponent;

/** Samples authored body and face poses together, with optional eye tracking. */
UCLASS(ClassGroup=(WordQuest), meta=(BlueprintSpawnableComponent))
class WORDQUESTUE_API UWordQuestNpcMotion : public UActorComponent
{
 GENERATED_BODY()
public:
 UWordQuestNpcMotion();
 virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
 virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
 UFUNCTION(BlueprintCallable) bool Configure(const FString& Role, const FString& Scene);
 UFUNCTION(BlueprintCallable) void SetGazeTarget(FVector Location);
 UFUNCTION(BlueprintCallable) void ClearGazeTarget();
 UFUNCTION(BlueprintPure) FString GetMotionState() const;
 static FString PoseForActivity(const FString& Activity);
private:
 void CollectMeshes();
 void InitializeAuthoredIdle();
 void UpdateAuthoredIdle(float DeltaTime);
 void UpdateHeldBook();
 TWeakObjectPtr<AActor> HeldBook;
 TWeakObjectPtr<AActor> ChessBoard;
 TWeakObjectPtr<class UWordQuestFaceGaze> FaceGaze;
 TWeakObjectPtr<USkeletalMeshComponent> ReadingBody;
 FDelegateHandle BookPoseHandle;
 bool SetMorph(FName Name, float Value);
 UPROPERTY() TArray<TObjectPtr<USkeletalMeshComponent>> Meshes;
 UPROPERTY() TArray<TObjectPtr<USkeletalMeshComponent>> IdleMeshes;
 UPROPERTY() TObjectPtr<class UAnimSequence> IdleSequence;
 float IdleTime = 0.f, IdleRate = 1.f;
 FString PoseName, CurrentRole, CurrentScene;
 FVector GazeTarget = FVector::ZeroVector;
 FRotator SmoothedLook = FRotator::ZeroRotator;
 float Clock = 0.f, NextBlink = 3.f, BlinkElapsed = -1.f;
 bool bHadTarget = false, bGazeActive = false, bPoseApplied = false, bBlinkAvailable = false, bBreathAvailable = false, bEyeMorphAvailable = false;
};
