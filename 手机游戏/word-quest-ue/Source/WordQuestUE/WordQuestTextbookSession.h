#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "WordQuestTextbookSession.generated.h"

/** Persistent book completion and a separate replay cycle for the opening story. */
UCLASS()
class UWordQuestTextbookSession : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    bool HasCompleted(int32 Unit, int32 Section) const { return Archive.Contains(FIntPoint(Unit, Section)); }
    int32 CompletedCount() const { return Archive.Num(); }
    bool HasSaveError() const { return bSaveError; }
    int32 NextUnread() const;

    void CompleteArticle(int32 Unit, int32 Section)
    {
        if (Unit < 1 || Unit > 6 || Section < 0 || Section >= 3) return;
        const FIntPoint Key(Unit, Section);
        CompletedArticles.Add(Key);
        if (!Archive.Contains(Key) || bSaveError)
        {
            Archive.Add(Key);
            SaveProgress();
        }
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
    void SaveProgress();
    bool bPersistent = false;
    bool bSaveError = false;
    TSet<FIntPoint> Archive;
    TSet<FIntPoint> CompletedArticles;
};
