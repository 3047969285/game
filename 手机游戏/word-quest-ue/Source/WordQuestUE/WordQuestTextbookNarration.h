#pragma once

#include "CoreMinimal.h"
#include "UObject/WeakObjectPtr.h"

class UAudioComponent;
class UObject;

struct FWordQuestNarratedParagraph
{
    FString WavePath;
    TArray<FString> Sentences;
    TArray<FVector2D> SentenceTimes;

    bool Load(int32 Unit, const FString& Section, int32 Paragraph, const FString& Text);
};

class FWordQuestTextbookNarration
{
public:
    UAudioComponent* PlaySentence(UObject* WorldContext, const FWordQuestNarratedParagraph& Paragraph,
        int32 Sentence, float& Duration);
    void Stop();
    void SetPaused(bool bPaused) const;

private:
    TWeakObjectPtr<UAudioComponent> Audio;
    FString LoadedWavePath;
    TArray<uint8> WaveFile;
};
