#include "WordQuestTextbookNarration.h"

#include "Audio.h"
#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundWaveProcedural.h"

bool FWordQuestNarratedParagraph::Load(int32 Unit, const FString& Section, int32 Paragraph,
    const FString& Text)
{
    const FString Path = FPaths::ProjectContentDir() / FString::Printf(
        TEXT("Data/vo/textbook/unit%02d/vo.tb.unit%02d.%s.p%02d"), Unit, Unit, *Section, Paragraph);
    FString Raw;
    FString SourceText;
    TSharedPtr<FJsonObject> Metadata;
    const TArray<TSharedPtr<FJsonValue>>* Entries = nullptr;
    if (!FFileHelper::LoadFileToString(Raw, *(Path + TEXT(".json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw), Metadata) || !Metadata ||
        !Metadata->TryGetStringField(TEXT("text"), SourceText) || SourceText != Text ||
        !Metadata->TryGetArrayField(TEXT("sentences"), Entries) || Entries->IsEmpty())
    {
        return false;
    }

    FWordQuestNarratedParagraph Result;
    Result.WavePath = Path + TEXT(".wav");
    double PreviousEnd = 0;
    for (const auto& Entry : *Entries)
    {
        const auto* Object = Entry.IsValid() && Entry->Type == EJson::Object ? Entry->AsObject().Get() : nullptr;
        FString Sentence;
        double Start = 0;
        double End = 0;
        if (!Object || !Object->TryGetStringField(TEXT("text"), Sentence) || Sentence.IsEmpty() ||
            !Object->TryGetNumberField(TEXT("start"), Start) || !Object->TryGetNumberField(TEXT("end"), End) ||
            !FMath::IsFinite(Start) || !FMath::IsFinite(End) || Start < PreviousEnd || End <= Start)
        {
            return false;
        }
        PreviousEnd = End;
        Result.Sentences.Add(MoveTemp(Sentence));
        Result.SentenceTimes.Emplace(Start, End);
    }
    *this = MoveTemp(Result);
    return true;
}

UAudioComponent* FWordQuestTextbookNarration::PlaySentence(UObject* WorldContext,
    const FWordQuestNarratedParagraph& Paragraph, int32 Sentence, float& Duration)
{
    Stop();
    Duration = 0;
    if (!Paragraph.SentenceTimes.IsValidIndex(Sentence))
    {
        return nullptr;
    }
    if (LoadedWavePath != Paragraph.WavePath)
    {
        LoadedWavePath.Reset();
        WaveFile.Reset();
        if (!FFileHelper::LoadFileToArray(WaveFile, *Paragraph.WavePath))
        {
            return nullptr;
        }
        LoadedWavePath = Paragraph.WavePath;
    }

    FWaveModInfo Wave;
    if (!Wave.ReadWaveInfo(WaveFile.GetData(), WaveFile.Num()) ||
        *Wave.pFormatTag != FWaveModInfo::WAVE_INFO_FORMAT_PCM || *Wave.pBitsPerSample != 16 ||
        *Wave.pChannels != 1 || *Wave.pSamplesPerSec == 0)
    {
        return nullptr;
    }
    const int32 Rate = static_cast<int32>(*Wave.pSamplesPerSec);
    const int64 TotalSamples = Wave.SampleDataSize / sizeof(int16);
    const FVector2D Times = Paragraph.SentenceTimes[Sentence];
    const int64 Start = FMath::RoundToInt64(Times.X * Rate);
    const int64 End = FMath::Min(FMath::RoundToInt64(Times.Y * Rate), TotalSamples);
    if (Start < 0 || End <= Start || Times.Y > double(TotalSamples) / Rate + .005)
    {
        return nullptr;
    }

    auto* Voice = NewObject<USoundWaveProcedural>(WorldContext);
    Voice->SetSampleRate(Rate);
    Voice->NumChannels = 1;
    Voice->Duration = float(End - Start) / Rate;
    Voice->QueueAudio(Wave.SampleDataStart + Start * sizeof(int16),
        static_cast<int32>((End - Start) * sizeof(int16)));
    Audio = UGameplayStatics::SpawnSound2D(WorldContext, Voice, .8f);
    if (Audio.IsValid())
    {
        Duration = Voice->Duration;
    }
    return Audio.Get();
}

void FWordQuestTextbookNarration::Stop()
{
    if (auto* Component = Audio.Get())
    {
        Component->Stop();
    }
    Audio.Reset();
}

void FWordQuestTextbookNarration::SetPaused(bool bPaused) const
{
    if (auto* Component = Audio.Get())
    {
        Component->SetPaused(bPaused);
    }
}
