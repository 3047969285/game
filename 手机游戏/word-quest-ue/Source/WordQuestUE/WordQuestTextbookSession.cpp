#include "WordQuestTextbookSession.h"
#include "WordQuestArticleRoute.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/App.h"
#include "CoreGlobals.h"

namespace
{
    FString BookFile()
    {
        return FPaths::ProjectSavedDir() / TEXT("Player/RW3-v1.progress");
    }
    constexpr int32 Count = FWordQuestArticleRoute::ArticleCount;
    static_assert(Count == 18, "Migrate the v1 progress format before changing article count");
}

void UWordQuestTextbookSession::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    bPersistent = !GIsEditor && !IsRunningCommandlet() && !FApp::IsUnattended()
        && FPlatformMisc::GetEnvironmentVariable(TEXT("WQ_TEXTBOOK_ENGINE_QA")) != TEXT("1");
    if (!bPersistent || !IFileManager::Get().FileExists(*BookFile())) return;
    FString Data;
    if (!FFileHelper::LoadFileToString(Data, *BookFile()) || Data.Len() != Count ||
        !Data.Replace(TEXT("0"), TEXT("")).Replace(TEXT("1"), TEXT("")).IsEmpty())
    {
        // Do not overwrite an unreadable or future-format save.
        bPersistent = false;
        bSaveError = true;
        UE_LOG(LogTemp, Warning, TEXT("RW3 progress unreadable, using session only"));
        return;
    }
    for (int32 Index = 0; Index < Count; ++Index)
    {
        if (Data[Index] == '1') Archive.Add(FIntPoint(Index / 3 + 1, Index % 3));
    }
    CompletedArticles = Archive;
    // Replaying a completed first unit should not trigger its epilogue after a single text.
    if (IsUnitComplete(1)) ResetUnit(1);
}

int32 UWordQuestTextbookSession::NextUnread() const
{
    for (int32 Index = 0; Index < Count; ++Index)
    {
        if (!HasCompleted(Index / 3 + 1, Index % 3)) return Index;
    }
    return INDEX_NONE;
}

void UWordQuestTextbookSession::SaveProgress()
{
    if (!bPersistent) return;
    FString Data;
    for (int32 Index = 0; Index < Count; ++Index)
    {
        Data.AppendChar(HasCompleted(Index / 3 + 1, Index % 3) ? '1' : '0');
    }
    const FString Path = BookFile();
    const FString Temp = Path + TEXT(".tmp");
    IFileManager& Files = IFileManager::Get();
    Files.MakeDirectory(*FPaths::GetPath(Path), true);
    bSaveError = !FFileHelper::SaveStringToFile(Data, *Temp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)
        || !Files.Move(*Path, *Temp, true, false);
    if (bSaveError) UE_LOG(LogTemp, Warning, TEXT("Failed to save RW3 progress"));
}
