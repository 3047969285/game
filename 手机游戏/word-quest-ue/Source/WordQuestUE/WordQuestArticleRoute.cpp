#include "WordQuestArticleRoute.h"

#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "UObject/Object.h"

TOptional<FWordQuestArticleRoute> FWordQuestArticleRoute::FromWorld(const UObject* WorldContext)
{
    if (!WorldContext || !WorldContext->GetWorld())
    {
        return {};
    }

    const FString MapName = UGameplayStatics::GetCurrentLevelName(WorldContext, true);
    for (int32 Index = 0; Index < ArticleCount; ++Index)
    {
        const FWordQuestArticleRoute Route(Index);
        if (MapName == FPackageName::GetShortName(Route.GetPackageName()))
        {
            return Route;
        }
    }
    return {};
}

FString FWordQuestArticleRoute::GetSectionKey() const
{
    return FString::Printf(TEXT("section_%c"), TCHAR('a' + GetSectionIndex()));
}

FString FWordQuestArticleRoute::GetLabel() const
{
    return FString::Printf(TEXT("Unit %02d / Text %c"), GetUnit(), GetSectionLetter());
}

FString FWordQuestArticleRoute::GetPackageName() const
{
    return FString::Printf(TEXT("/Game/Memory/Scenes/U%02d/L_U%02d_%c"), GetUnit(), GetUnit(), GetSectionLetter());
}

bool FWordQuestArticleRoute::IsAvailable() const
{
    return IsValid() && FPackageName::DoesPackageExist(GetPackageName());
}

bool FWordQuestArticleRoute::Open(const UObject* WorldContext) const
{
    if (!WorldContext || !WorldContext->GetWorld() || !IsAvailable())
    {
        return false;
    }

    UGameplayStatics::SetGamePaused(WorldContext, false);
    UGameplayStatics::OpenLevel(WorldContext, FName(*GetPackageName()));
    return true;
}
