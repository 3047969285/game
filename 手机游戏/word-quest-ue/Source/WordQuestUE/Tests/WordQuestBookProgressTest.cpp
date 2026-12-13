#include "WordQuestTextbookSession.h"
#include "Engine/GameInstance.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FWordQuestBookProgressTest, "WordQuest.Textbook.BookProgress",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FWordQuestBookProgressTest::RunTest(const FString& Parameters)
{
    // No Initialize call: this transient session cannot read or modify the player's file.
    UGameInstance* Owner = NewObject<UGameInstance>();
    UWordQuestTextbookSession* Book = NewObject<UWordQuestTextbookSession>(Owner);
    TestEqual(TEXT("Initial recommendation"), Book->NextUnread(), 0);
    Book->CompleteArticle(7, 0);
    Book->CompleteArticle(1, -1);
    Book->CompleteArticle(1, 3);
    TestEqual(TEXT("Ignore invalid routes"), Book->CompletedCount(), 0);
    Book->CompleteArticle(6, 2);
    Book->CompleteArticle(6, 2);
    TestEqual(TEXT("Repeat is idempotent"), Book->CompletedCount(), 1);
    TestEqual(TEXT("Last text cannot skip the book"), Book->NextUnread(), 0);
    for (int32 Index = 0; Index < 17; ++Index)
    {
        TestEqual(TEXT("First unread"), Book->NextUnread(), Index);
        Book->CompleteArticle(Index / 3 + 1, Index % 3);
    }
    TestEqual(TEXT("Completed book"), Book->CompletedCount(), 18);
    TestEqual(TEXT("No additional text"), Book->NextUnread(), INDEX_NONE);
    TestTrue(TEXT("Epilogue available"), Book->IsUnitComplete(1));
    Book->ResetUnit(1);
    TestFalse(TEXT("New story cycle"), Book->IsUnitComplete(1));
    TestEqual(TEXT("Replay preserves book history"), Book->CompletedCount(), 18);
    for (int32 Section = 0; Section < 3; ++Section)
    {
        Book->CompleteArticle(1, Section);
        TestEqual(TEXT("Replay all three texts"), Book->IsUnitComplete(1), Section == 2);
    }
    return true;
}
#endif
