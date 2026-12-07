#pragma once

#include "CoreMinimal.h"
#include "Misc/Optional.h"

class UObject;

/** A position in the six-unit textbook, independent of editor and PIE map names. */
struct FWordQuestArticleRoute
{
    static constexpr int32 UnitCount = 6;
    static constexpr int32 SectionsPerUnit = 3;
    static constexpr int32 ArticleCount = UnitCount * SectionsPerUnit;
    static constexpr int32 DirectoryActionBase = 10000;
    static constexpr int32 OpenDirectoryAction = -40;
    static constexpr int32 SceneInteractionAction = -41;
    static constexpr int32 AcknowledgeSceneAction = -42;
    static constexpr int32 ReturnTo2090Action = -43;
    static constexpr int32 SuspendExerciseAction = -46;
    static constexpr const TCHAR* OpeningMap = TEXT("/Game/Maps/L_Opening2090");
    static constexpr const TCHAR* EpilogueOption = TEXT("Unit01Epilogue");

    explicit FWordQuestArticleRoute(int32 InIndex) : Index(InIndex) {}

    static TOptional<FWordQuestArticleRoute> FromWorld(const UObject* WorldContext);

    bool IsValid() const { return Index >= 0 && Index < ArticleCount; }
    int32 GetUnit() const { return Index / SectionsPerUnit + 1; }
    int32 GetSectionIndex() const { return Index % SectionsPerUnit; }
    int32 GetDirectoryAction() const { return DirectoryActionBase + Index; }
    FWordQuestArticleRoute Next() const { return FWordQuestArticleRoute(Index + 1); }

    FString GetSectionKey() const;
    FString GetLabel() const;
    FString GetPackageName() const;
    bool IsAvailable() const;
    bool Open(const UObject* WorldContext) const;

private:
    TCHAR GetSectionLetter() const { return TCHAR('A' + GetSectionIndex()); }
    int32 Index;
};
