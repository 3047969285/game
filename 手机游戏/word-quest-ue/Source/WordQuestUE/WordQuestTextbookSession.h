#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "WordQuestTextbookSession.generated.h"

/** Tracks completed articles across map loads in the current play session. */
UCLASS()
class UWordQuestTextbookSession : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    void CompleteArticle(int32 Unit, int32 Section)
    {
        CompletedArticles.Add(FIntPoint(Unit, Section));
    }

    void ResetUnit(int32 Unit)
    {
        for (int32 Section = 0; Section < 3; ++Section)
        {
            CompletedArticles.Remove(FIntPoint(Unit, Section));
        }
    }

    bool IsUnitComplete(int32 Unit) const
    {
        return CompletedArticles.Contains(FIntPoint(Unit, 0)) &&
            CompletedArticles.Contains(FIntPoint(Unit, 1)) &&
            CompletedArticles.Contains(FIntPoint(Unit, 2));
    }

private:
    TSet<FIntPoint> CompletedArticles;
};
