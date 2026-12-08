#pragma once

#include "Animation/AnimInstance.h"
#include "WordQuestFaceGaze.generated.h"

class UAnimSequence;

UCLASS(Transient)
class UWordQuestFaceGaze : public UAnimInstance
{
 GENERATED_BODY()
public:
 UPROPERTY(Transient) TObjectPtr<UAnimSequence> Sequence;
 TWeakObjectPtr<USkeletalMeshComponent> BodySource;
 bool bShareLocalPose = false;
 FVector Target = FVector::ZeroVector;
 float Time = 0.f;
 float Weight = 0.f;
protected:
 virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
 virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
