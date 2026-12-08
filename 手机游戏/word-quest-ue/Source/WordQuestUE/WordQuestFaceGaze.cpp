#include "WordQuestFaceGaze.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimNodeBase.h"
#include "BoneContainer.h"
#include "BonePose.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace
{
class FFaceGazeProxy final : public FAnimInstanceProxy
{
public:
 explicit FFaceGazeProxy(UWordQuestFaceGaze* Instance) : FAnimInstanceProxy(Instance) {}
 void PreUpdate(UAnimInstance* Instance, float Delta) override
 {
  FAnimInstanceProxy::PreUpdate(Instance, Delta);
  const auto* Face = CastChecked<UWordQuestFaceGaze>(Instance);
  Sequence = Face->Sequence.Get();
  bShareLocalPose = Face->bShareLocalPose;
  USkeletalMeshComponent* Body = Face->BodySource.Get();
  if (Body)
  {
   // The face and body can have distinct reference proportions. Copy shared
   // joints in component space, then evaluate the facial-only bones locally.
   if (Source.Get() != Body)
   {
    Source = Body;

    const auto& Ref = Face->GetSkelMeshComponent()->GetSkeletalMeshAsset()->GetSkeleton()->GetReferenceSkeleton();
    Shared.Init(INDEX_NONE, Ref.GetNum());
    for (int32 I = 0; I < Ref.GetNum(); ++I)
    {
     const int32 BodyIndex = Body->GetBoneIndex(Ref.GetBoneName(I));
     Shared[I] = BodyIndex;
    }
   }
   BodyPose = bShareLocalPose ? Body->GetBoneSpaceTransforms() : Body->GetComponentSpaceTransforms();
   BodyToFace = Body->GetComponentTransform().GetRelativeTransform(Face->GetSkelMeshComponent()->GetComponentTransform());
  }
  else BodyPose.Reset();
  Time = Face->Time;
  Weight = Face->Weight;
  const FTransform& Mesh = Face->GetSkelMeshComponent()->GetComponentTransform();
  Target = Mesh.InverseTransformPosition(Face->Target);
  Up = Mesh.InverseTransformVectorNoScale(FVector::UpVector);
 }

 bool Evaluate(FPoseContext& Output) override
 {
  if (!Sequence) return false;
  if (!BodyPose.IsEmpty())
  {
   Output.ResetToRefPose();
   const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
   if (!bShareLocalPose) ResolvedPose.SetNumUninitialized(Output.Pose.GetNumBones());
   for (const FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
   {
    const int32 SkeletonIndex = Bones.GetSkeletonIndex(Index);
    const int32 BodyIndex = Shared.IsValidIndex(SkeletonIndex) ? Shared[SkeletonIndex] : INDEX_NONE;
    if (bShareLocalPose)
    {
     if (BodyPose.IsValidIndex(BodyIndex)) Output.Pose[Index] = BodyPose[BodyIndex];
     continue;
    }
    const FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(Index);
    const FTransform ParentPose = Parent.IsValid() ? ResolvedPose[Parent.GetInt()] : FTransform::Identity;
    if (BodyPose.IsValidIndex(BodyIndex))
    {
     ResolvedPose[Index.GetInt()] = BodyPose[BodyIndex] * BodyToFace;
     Output.Pose[Index] = ResolvedPose[Index.GetInt()].GetRelativeTransform(ParentPose);
    }
    else ResolvedPose[Index.GetInt()] = Output.Pose[Index] * ParentPose;
   }
  }
  else
  {
   FAnimationPoseData Data(Output);
   Sequence->GetAnimationPose(Data, FAnimExtractContext(Time));
  }
  if (Weight <= KINDA_SMALL_NUMBER) return true;

  const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
  const auto Find = [&Bones](FName Name)
  {
   const int32 Index = Bones.GetSkeletonAsset()->GetReferenceSkeleton().FindBoneIndex(Name);
   return Index == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.GetCompactPoseIndexFromSkeletonIndex(Index);
  };
  const FCompactPoseBoneIndex Left = Find(TEXT("FACIAL_L_Eye"));
  const FCompactPoseBoneIndex Right = Find(TEXT("FACIAL_R_Eye"));
  const FCompactPoseBoneIndex Head = Find(TEXT("head"));
  if (!Left.IsValid() || !Right.IsValid() || !Head.IsValid()) return true;

  FCSPose<FCompactPose> ComponentPose;
  ComponentPose.InitPose(Output.Pose);
  const FVector L = ComponentPose.GetComponentSpaceTransform(Left).GetTranslation();
  const FVector R = ComponentPose.GetComponentSpaceTransform(Right).GetTranslation();
  const FVector Across = (L - R).GetSafeNormal();
  const FVector Forward = FVector::VectorPlaneProject(
   FVector::VectorPlaneProject((L + R) * .5 - ComponentPose.GetComponentSpaceTransform(Head).GetTranslation(), Up), Across).GetSafeNormal();
  if (Forward.IsNearlyZero()) return true;

  for (FCompactPoseBoneIndex Eye : {Left, Right})
  {
   const FTransform Current = ComponentPose.GetComponentSpaceTransform(Eye);
   const FVector Desired = (Target - Current.GetTranslation()).GetSafeNormal();
   if (Desired.IsNearlyZero() || FVector::DotProduct(Forward, Desired) < .25) continue;
   const FQuat Swing = FQuat::FindBetweenNormals(Forward, Desired);
   const double Angle = Swing.GetAngle();
   if (Angle <= UE_SMALL_NUMBER) continue;
   const FQuat Limited = FQuat::Slerp(FQuat::Identity, Swing,
    Weight * FMath::Min(1., FMath::DegreesToRadians(14.) / Angle));
   const FQuat Parent = ComponentPose.GetComponentSpaceTransform(Bones.GetParentBoneIndex(Eye)).GetRotation();
   Output.Pose[Eye].SetRotation((Parent.Inverse() * Limited * Current.GetRotation()).GetNormalized());
  }
  return true;
 }
private:
 TWeakObjectPtr<USkeletalMeshComponent> Source;
 TArray<int32> Shared;
 TArray<FTransform> BodyPose, ResolvedPose;
 FTransform BodyToFace = FTransform::Identity;
 const UAnimSequence* Sequence = nullptr;
 FVector Target = FVector::ZeroVector;
 FVector Up = FVector::UpVector;
 bool bShareLocalPose = false;
 float Time = 0.f;
 float Weight = 0.f;
};
}

FAnimInstanceProxy* UWordQuestFaceGaze::CreateAnimInstanceProxy() { return new FFaceGazeProxy(this); }
void UWordQuestFaceGaze::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }
