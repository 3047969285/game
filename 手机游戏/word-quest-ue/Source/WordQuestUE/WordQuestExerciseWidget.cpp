#include "WordQuestExerciseWidget.h"
#include "TextureResource.h"
#include "WordQuestMemoryDirector.h"
#include "WordQuestArticleRoute.h"
#include "WordQuestWorldTextFont.h"
#include "Blueprint/WidgetTree.h"
#include "Components/VerticalBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Slate/WidgetRenderer.h"
#include "Engine/TextureRenderTarget2D.h"
#include "ImageUtils.h"
#include "RenderingThread.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/PanelWidget.h"
#include "Components/Border.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/TextBlock.h"
#include "Components/EditableTextBox.h"
#include "Components/SizeBox.h"
#include "Styling/CoreStyle.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Rendering/DrawElements.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/DateTime.h"
namespace {
const FLinearColor Ink(.96,.98,1,1),Warm(1,.69,.43,1);
FSlateFontInfo ReadingFont(const FString& Text,int32 Size,bool bEmphasis=false)
{
 for(TCHAR Character:Text)
  if((Character>=0x2e80&&Character<=0x9fff)||(Character>=0xff00&&Character<=0xffef)) return WordQuestWorldTextFont(Size);
 return FCoreStyle::GetDefaultFontStyle(bEmphasis?TEXT("Bold"):TEXT("Regular"),Size);
}
FString Str(TSharedPtr<FJsonObject> O,const FString& K){FString S;if(O)O->TryGetStringField(K,S);return S;}
FString Normal(FString S){S=S.TrimStartAndEnd().ToLower();S.ReplaceInline(TEXT("’"),TEXT("'"));while(S.Contains(TEXT("  ")))S.ReplaceInline(TEXT("  "),TEXT(" "));return S;}
FString Value(TSharedPtr<FJsonValue> V){if(!V||V->IsNull())return TEXT("");if(V->Type==EJson::String)return V->AsString();if(V->Type==EJson::Number)return FString::FromInt(int32(V->AsNumber()));if(V->Type==EJson::Array){TArray<FString> A;for(auto X:V->AsArray())A.Add(Value(X));return FString::Join(A,TEXT(" | "));}return TEXT("");}
}
void UWordQuestMemoryButton::Press(){if(Host)Host->HandleAction(Value);}
void UWordQuestExerciseWidget::Setup(UWordQuestMemoryDirector* D){Director=D;Rebuild();}
void UWordQuestExerciseWidget::AddText(const FString& Text,int32 Size,bool bEmphasis)
{
 if(Text.IsEmpty()) return;
 auto* Label=WidgetTree->ConstructWidget<UTextBlock>();
 Label->SetText(FText::FromString(Text));
 Label->SetColorAndOpacity(bEmphasis?Ink:FLinearColor(.82f,.88f,.94f,1.f));
 Label->SetFont(ReadingFont(Text,Size,bEmphasis&&Text.Len()<=160));
 Label->SetAutoWrapText(true);
 Label->SetLineHeightPercentage(1.24f);
 Label->SetApplyLineHeightToBottomLine(false);
 Body->AddChildToVerticalBox(Label)->SetPadding(FMargin(4,5,4,9));
}
UWordQuestMemoryButton* UWordQuestExerciseWidget::MakeButton(const FString& Text,int32 Value,bool bPrimary)
{
 auto* Button=WidgetTree->ConstructWidget<UWordQuestMemoryButton>();
 Button->Host=this;
 Button->Value=Value;
 auto Style=Button->GetStyle();
 Style.Normal=FSlateRoundedBoxBrush(bPrimary?FLinearColor(.05f,.22f,.25f):FLinearColor(.035f,.055f,.085f),6.f);
 Style.Hovered=FSlateRoundedBoxBrush(FLinearColor(.075f,.26f,.29f),6.f);
 Style.Pressed=FSlateRoundedBoxBrush(FLinearColor(.04f,.16f,.19f),6.f);
 Button->SetStyle(Style);
 Button->OnClicked.AddDynamic(Button,&UWordQuestMemoryButton::Press);
 auto* Label=WidgetTree->ConstructWidget<UTextBlock>();
 Label->SetText(FText::FromString(Text));
 Label->SetAutoWrapText(true);
 Label->SetColorAndOpacity(Ink);
 Label->SetFont(ReadingFont(Text,20,bPrimary));
 Label->SetLineHeightPercentage(1.18f);
 Label->SetMargin(FMargin(12,8));
 Button->AddChild(Label);
 return Button;
}
void UWordQuestExerciseWidget::AddButton(const FString& Text,int32 Value)
{
 Body->AddChildToVerticalBox(MakeButton(Text,Value))->SetPadding(FMargin(0,3));
}
void UWordQuestExerciseWidget::Rebuild(){
 if(!Body){
 WidgetTree=NewObject<UWidgetTree>(this,TEXT("MemoryWidgetTree"));
 auto* Layers=WidgetTree->ConstructWidget<UOverlay>();
 WidgetTree->RootWidget=Layers;
 ExerciseFrame=WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(),TEXT("MemoryFrame"));
 ExerciseFrame->SetBrush(FSlateRoundedBoxBrush(FLinearColor(.017f,.024f,.04f,.98f),12.f));
 ExerciseFrame->SetPadding(FMargin(28,20));
 auto* FrameSlot=Layers->AddChildToOverlay(ExerciseFrame);
 FrameSlot->SetHorizontalAlignment(HAlign_Center);
 FrameSlot->SetVerticalAlignment(VAlign_Center);
 FrameSlot->SetPadding(FMargin(26,75,26,24));

 auto* CaptionWidth=WidgetTree->ConstructWidget<USizeBox>();
 CaptionWidth->SetWidthOverride(760.f);
 auto* CaptionSlot=Layers->AddChildToOverlay(CaptionWidth);
 CaptionSlot->SetHorizontalAlignment(HAlign_Center);
 CaptionSlot->SetVerticalAlignment(VAlign_Bottom);
 CaptionSlot->SetPadding(FMargin(26,0,26,38));
 CaptionFrame=WidgetTree->ConstructWidget<UBorder>();
 CaptionFrame->SetBrush(FSlateRoundedBoxBrush(FLinearColor(.014f,.021f,.034f,.92f),10.f));
 CaptionFrame->SetPadding(FMargin(24,14));
 CaptionWidth->AddChild(CaptionFrame);
 ReadingCaption=WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("ReadingCaption"));
 ReadingCaption->SetColorAndOpacity(Ink);
 ReadingCaption->SetJustification(ETextJustify::Left);
 ReadingCaption->SetLineHeightPercentage(1.22f);
 ReadingCaption->SetApplyLineHeightToBottomLine(false);
 ReadingCaption->SetAutoWrapText(true);
 CaptionFrame->AddChild(ReadingCaption);
 auto* TaskWidth=WidgetTree->ConstructWidget<USizeBox>();
 TaskWidth->SetMaxDesiredWidth(540.f);
 auto* TaskSlot=Layers->AddChildToOverlay(TaskWidth);
 TaskSlot->SetHorizontalAlignment(HAlign_Left);
 TaskSlot->SetVerticalAlignment(VAlign_Top);
 TaskSlot->SetPadding(FMargin(24,20,24,0));
 auto* TaskBackground=WidgetTree->ConstructWidget<UBorder>();
 TaskBackground->SetBrushColor(FLinearColor(.015f,.027f,.037f,.86f));
 TaskBackground->SetPadding(FMargin(13,9));
 TaskBackground->SetVisibility(ESlateVisibility::Collapsed);
 TaskWidth->AddChild(TaskBackground);
 LearningTask=WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("LearningTask"));
 LearningTask->SetFont(WordQuestWorldTextFont(19));
 LearningTask->SetColorAndOpacity(FLinearColor(.91f,.97f,1.f,1.f));
 LearningTask->SetAutoWrapText(true);
 LearningTask->SetVisibility(ESlateVisibility::HitTestInvisible);
 TaskBackground->AddChild(LearningTask);
 auto* Limit=WidgetTree->ConstructWidget<USizeBox>();
 Limit->SetWidthOverride(730.f);
 Limit->SetMaxDesiredHeight(540.f);
 ExerciseFrame->AddChild(Limit);
 auto* Form=WidgetTree->ConstructWidget<UVerticalBox>();
 Limit->AddChild(Form);
 auto* Heading=WidgetTree->ConstructWidget<UTextBlock>();
 Heading->SetText(FText::FromString(TEXT("记忆练习")));
 Heading->SetFont(WordQuestWorldTextFont(22));
 Heading->SetColorAndOpacity(Ink);
 Form->AddChildToVerticalBox(Heading)->SetPadding(FMargin(4,0,4,12));
 ExerciseScroll=WidgetTree->ConstructWidget<UScrollBox>();
 Form->AddChildToVerticalBox(ExerciseScroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
 Body=WidgetTree->ConstructWidget<UVerticalBox>();
 ExerciseScroll->AddChild(Body);
 Response=WidgetTree->ConstructWidget<UVerticalBox>();
 Form->AddChildToVerticalBox(Response)->SetPadding(FMargin(0,12,0,0));
 SetExercisePresentation(false,false);
 }else
 {
  Body->ClearChildren();
  Response->ClearChildren();
 }
 Input=nullptr;Feedback=nullptr;LinkLeft=nullptr;LinkRight=nullptr;
 if(bExercise)
 {
  DrawItem();
  if(Input)
  {
   Body->RemoveChild(Input);
   Response->AddChildToVerticalBox(Input)->SetPadding(FMargin(0,0,0,8));
   auto Style=Input->GetWidgetStyle();
   Style.TextStyle.SetFont(ReadingFont(FString(),21));
   Style.Padding=FMargin(12,9);
   Input->SetWidgetStyle(Style);
   Input->OnTextCommitted.AddDynamic(this,&UWordQuestExerciseWidget::OnAnswerCommitted);
  }
  auto* Actions=WidgetTree->ConstructWidget<UHorizontalBox>();
  Response->AddChild(Actions);
  Actions->AddChildToHorizontalBox(MakeButton(TEXT("暂离 · Esc"),FWordQuestArticleRoute::SuspendExerciseAction))
   ->SetPadding(FMargin(0,0,10,0));
  Actions->AddChildToHorizontalBox(MakeButton(bAccepted?TEXT("继续"):TEXT("提交答案"),bAccepted?-3:-2,true));
 }
 ReadingCaption->SetFont(ReadingFont(Sentence,27));
 ReadingCaption->SetText(FText::FromString(Sentence));
 InvalidateLayoutAndVolatility();if(Director)Director->RebuildWorldFragments();
}
void UWordQuestExerciseWidget::ShowMemory(const FString& T,const FString& S,const FString& Zh,const FString& W){bExercise=false;Title=T;Sentence=S;Chinese=Zh;WordCard=W;Rebuild();}
bool UWordQuestExerciseWidget::ShowExercise(TSharedPtr<FJsonObject> E,int32 N,int32 End){const TArray<TSharedPtr<FJsonValue>>* List=nullptr;if(!E||!E->TryGetArrayField(TEXT("items"),List)||List->IsEmpty())return false;
 ExerciseData=E;Items=*List;ItemIndex=0;LastItem=Items.Num()-1;
 if(N>0){bool Found=false;for(int32 I=0;I<Items.Num();I++)if(int32(Items[I]->AsObject()->GetNumberField(TEXT("n")))==N){ItemIndex=LastItem=I;Found=true;break;}if(!Found)return false;if(End>N){bool LastFound=false;for(int32 I=ItemIndex;I<Items.Num();I++)if(int32(Items[I]->AsObject()->GetNumberField(TEXT("n")))==End){LastItem=I;LastFound=true;break;}if(!LastFound)return false;}}
 FirstItem=ItemIndex;
 ChoiceBank.Reset();const TArray<TSharedPtr<FJsonValue>>* Bank=nullptr;if(E->TryGetArrayField(TEXT("bank"),Bank))for(auto V:*Bank)ChoiceBank.Add(V->AsString());
 if(Str(E,TEXT("kind"))==TEXT("word_building")){
 TArray<FString> Parts;for(const FString& W:ChoiceBank){bool Split=false;for(const FString& Suffix:TArray<FString>{TEXT("ance"),TEXT("ence"),TEXT("tion"),TEXT("ment"),TEXT("ity"),TEXT("ed")})if(W.EndsWith(Suffix)&&W.Len()>Suffix.Len()+2){Parts.AddUnique(W.LeftChop(Suffix.Len()));Parts.AddUnique(TEXT("+")+Suffix);Split=true;break;}if(!Split)Parts.AddUnique(W);}ChoiceBank=Parts;
 }
 if(Str(E,TEXT("kind"))==TEXT("collocation")&&ChoiceBank.IsEmpty())for(auto V:Items){FString A=Value(V->AsObject()->TryGetField(TEXT("answer")));if(!A.IsEmpty())ChoiceBank.AddUnique(A);}
 TranslationLines.Reset();TranslationLineIndex=0;if(Str(E,TEXT("kind"))==TEXT("translation"))Str(Items[ItemIndex]->AsObject(),TEXT("prompt")).ParseIntoArray(TranslationLines,TEXT("。"),true);
 bClozeGroup=Str(E,TEXT("kind"))==TEXT("banked_cloze")&&N==0;
 bExercise=true;Selected=-1;Blanks.Reset();BuildTokens.Reset();Matches.Reset();LeftMatch=-1;ActiveBlank=0;bAccepted=false;LastResult.Reset();Rebuild();ExerciseScroll->ScrollToStart();return true;}
void UWordQuestExerciseWidget::DrawItem(){auto Item=Items[ItemIndex]->AsObject();FString Kind=Str(ExerciseData,TEXT("kind"));AddText(Str(ExerciseData,TEXT("instructions")),18);
 FString Passage=Str(ExerciseData,TEXT("passage"));
 if(!Passage.IsEmpty())
 {
  if(bClozeGroup)
   for(int32 I=0;I<Blanks.Num();I++)
    Passage.ReplaceInline(*FString::Printf(TEXT("{{%d}}"),I+1),Blanks[I].IsEmpty()?TEXT("____"):*Blanks[I]);
  Passage.ReplaceInline(TEXT("\r\n"),TEXT("\n"));
  TArray<FString> Paragraphs;
  Passage.ParseIntoArray(Paragraphs,TEXT("\n\n"),true);
  for(const FString& Paragraph:Paragraphs)
  {
   if(Paragraph.TrimStartAndEnd().IsEmpty())continue;
   AddText(Paragraph,23);
   auto* PassageLabel=CastChecked<UTextBlock>(Body->GetChildAt(Body->GetChildrenCount()-1));
   // Use the natural font metrics for long wraps to keep Slate line offsets contiguous.
   PassageLabel->SetLineHeightPercentage(1.f);
   if(bClozeGroup&&bAccepted)PassageLabel->SetColorAndOpacity(FLinearColor(.5,.85,.92));
  }
 }
 if(Kind==TEXT("translation")&&TranslationLines.IsValidIndex(TranslationLineIndex))AddText(FString::Printf(TEXT("%s。"),*TranslationLines[TranslationLineIndex]),23,true);else AddText(Str(Item,TEXT("prompt")),23,true);
 const TArray<TSharedPtr<FJsonValue>>* Options=nullptr;
 if(Item->TryGetArrayField(TEXT("options"),Options)&&!Options->IsEmpty()){
 for(int32 I=0;I<Options->Num();I++)AddButton(FString::Printf(TEXT("%s%c.  %s"),Selected==I?TEXT("✓  "):TEXT(""),TCHAR('A'+I),*(*Options)[I]->AsString()),I);
 }else{
 const TArray<TSharedPtr<FJsonValue>>* Bank=nullptr;ExerciseData->TryGetArrayField(TEXT("bank"),Bank);
 bool Fill=Kind==TEXT("banked_cloze")||Kind==TEXT("words_in_use")||Kind==TEXT("expressions_in_use");
 if(Fill&&Bank){auto Answer=Item->TryGetField(TEXT("answer"));int32 Count=bClozeGroup?Items.Num():(Answer&&Answer->Type==EJson::Array?Answer->AsArray().Num():1);
 if(Blanks.Num()!=Count)Blanks.SetNum(Count);
 for(int32 I=0;I<Count;I++)AddButton(FString::Printf(TEXT("%s BLANK %d  %s"),ActiveBlank==I?TEXT(">"):TEXT(" "),I+1,Blanks[I].IsEmpty()?TEXT("____"):*Blanks[I]),200+I);
 for(int32 I=0;I<Bank->Num();I++)AddButton((*Bank)[I]->AsString(),100+I);
 // Word form remains editable; selecting a bank base is not automatically accepted as an inflection.
 Input=WidgetTree->ConstructWidget<UEditableTextBox>();Input->SetForegroundColor(Ink);{auto S=Input->GetWidgetStyle();S.BackgroundImageNormal.TintColor=FSlateColor(FLinearColor(.01,.02,.035,1));S.BackgroundImageFocused.TintColor=S.BackgroundImageNormal.TintColor;S.BackgroundImageHovered.TintColor=S.BackgroundImageNormal.TintColor;S.ForegroundColor=FSlateColor(Ink);Input->SetWidgetStyle(S);}Input->SetHintText(FText::FromString(TEXT("Adjust the word form, then CHECK")));Input->SetText(FText::FromString(Blanks.IsValidIndex(ActiveBlank)?Blanks[ActiveBlank]:TEXT("")));Body->AddChild(Input);
 }else if(Kind==TEXT("word_building")){
 AddText(TEXT("ROOT + AFFIX → WORD"),17);for(int32 I=0;I<ChoiceBank.Num();I++)AddButton(ChoiceBank[I],3000+I);
 AddText(FString::Join(BuildTokens,TEXT(" + ")),21);Input=WidgetTree->ConstructWidget<UEditableTextBox>();Input->SetForegroundColor(Ink);{auto S=Input->GetWidgetStyle();S.BackgroundImageNormal.TintColor=FSlateColor(FLinearColor(.01,.02,.035,1));S.BackgroundImageFocused.TintColor=S.BackgroundImageNormal.TintColor;S.BackgroundImageHovered.TintColor=S.BackgroundImageNormal.TintColor;S.ForegroundColor=FSlateColor(Ink);Input->SetWidgetStyle(S);}Input->SetHintText(FText::FromString(TEXT("Combine a root and affix / type the resulting form")));Input->SetText(FText::FromString(FString::Join(BuildTokens,TEXT(""))));Body->AddChild(Input);AddButton(TEXT("CLEAR ROOT + AFFIX"),-5);
 }else if(Kind==TEXT("collocation")&&!ChoiceBank.IsEmpty()){
 AddText(TEXT("LEFT COLUMN → RIGHT COLUMN"),17);
 auto* Parent=Body.Get();auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();Parent->AddChild(Row);
 auto* Left=WidgetTree->ConstructWidget<UVerticalBox>();auto* Right=WidgetTree->ConstructWidget<UVerticalBox>();Row->AddChildToHorizontalBox(Left)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Row->AddChildToHorizontalBox(Right)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
 Body=Left;AddButton(Str(Item,TEXT("prompt")),1000+ItemIndex);LinkLeft=Cast<UButton>(Body->GetChildAt(Body->GetChildrenCount()-1));Body=Right;
 for(int32 I=0;I<ChoiceBank.Num();I++){AddButton(ChoiceBank[I],2000+I);if(Matches.Contains(ItemIndex)&&Matches.FindRef(ItemIndex)==I)LinkRight=Cast<UButton>(Body->GetChildAt(Body->GetChildrenCount()-1));}Body=Parent;
 }else{
 Input=WidgetTree->ConstructWidget<UEditableTextBox>();Input->SetForegroundColor(Ink);{auto S=Input->GetWidgetStyle();S.BackgroundImageNormal.TintColor=FSlateColor(FLinearColor(.01,.02,.035,1));S.BackgroundImageFocused.TintColor=S.BackgroundImageNormal.TintColor;S.BackgroundImageHovered.TintColor=S.BackgroundImageNormal.TintColor;S.ForegroundColor=FSlateColor(Ink);Input->SetWidgetStyle(S);}Input->SetHintText(FText::FromString(Kind==TEXT("translation")?TEXT("Type your translation"):TEXT("Type your answer in English")));Body->AddChild(Input);
 }
 }
 Feedback=WidgetTree->ConstructWidget<UTextBlock>();Feedback->SetFont(WordQuestWorldTextFont(22));Feedback->SetAutoWrapText(true);Feedback->SetColorAndOpacity(Warm);Feedback->SetText(FText::FromString(LastResult));
 if(bAccepted) Body->AddChild(Feedback);
 else Response->AddChild(Feedback);
}
FString UWordQuestExerciseWidget::AnswerString()const{if(Input)return Input->GetText().ToString();return Selected>=0?FString::FromInt(Selected):TEXT("");}
void UWordQuestExerciseWidget::HandleAction(int32 V){if(!Director)return;
 if(V>=FWordQuestArticleRoute::DirectoryActionBase||V==-30||
    (V<=FWordQuestArticleRoute::OpenDirectoryAction&&V>=FWordQuestArticleRoute::SuspendExerciseAction)){Director->HandleWorldAction(V);return;}
 if(V==-1){Director->Advance();return;}if(V==-4){Director->SetChineseEnabled(Chinese.IsEmpty());return;}
 if(!bExercise)return;if(V==-2){if(!bAccepted)Submit();return;}if(V==-3&&bAccepted){if(TranslationLines.IsValidIndex(TranslationLineIndex+1)){TranslationLineIndex++;bAccepted=false;LastResult.Reset();Rebuild();ExerciseScroll->ScrollToStart();return;}if(ItemIndex<LastItem&&!bClozeGroup){ItemIndex++;Selected=-1;Blanks.Reset();BuildTokens.Reset();bAccepted=false;LastResult.Reset();Rebuild();ExerciseScroll->ScrollToStart();}else {bExercise=false;Director->ExerciseCompleted();}return;}
 if(bAccepted)return;
 if(V==-5){BuildTokens.Reset();Rebuild();return;}
 if(V>=3000){if(ChoiceBank.IsValidIndex(V-3000)){FString Token=ChoiceBank[V-3000];Token.RemoveFromStart(TEXT("+"));BuildTokens.Add(Token);}}
 else if(V>=2000){if(LeftMatch==ItemIndex&&ChoiceBank.IsValidIndex(V-2000)){Matches.Add(ItemIndex,V-2000);Selected=V-2000;}}
 else if(V>=1000){LeftMatch=V-1000;}
 else if(V>=200){if(Input&&Blanks.IsValidIndex(ActiveBlank))Blanks[ActiveBlank]=Input->GetText().ToString();ActiveBlank=V-200;}
 else if(V>=100){const auto& Bank=ExerciseData->GetArrayField(TEXT("bank"));if(Input&&Blanks.IsValidIndex(ActiveBlank))Blanks[ActiveBlank]=Input->GetText().ToString();if(Blanks.IsValidIndex(ActiveBlank)&&Bank.IsValidIndex(V-100))Blanks[ActiveBlank]=Bank[V-100]->AsString();}
 else Selected=V;
 Rebuild();
}
void UWordQuestExerciseWidget::Submit(){auto Item=Items[ItemIndex]->AsObject();FString Kind=Str(ExerciseData,TEXT("kind"));FString Answer=AnswerString();auto Expected=Item->TryGetField(TEXT("answer"));
 bool Open=Kind==TEXT("translation")||Kind==TEXT("critical")||Kind==TEXT("structure_writing")||Kind==TEXT("pre_reading")||(Kind==TEXT("understanding")&&!Item->HasField(TEXT("options")))||!Expected||Expected->IsNull()||Str(Item,TEXT("answer_source"))==TEXT("open");
 if(Open){if(Answer.TrimStartAndEnd().IsEmpty()){LastResult=TEXT("Write a response before saving.");}else{if(!PersistNote(Answer)){LastResult=TEXT("Notebook could not be saved. Your response is still available; please retry.");if(Feedback)Feedback->SetText(FText::FromString(LastResult));return;}bAccepted=true;LastResult=TEXT("SAVED TO NOTEBOOK · Compare and reflect");if(Expected&&!Expected->IsNull()&&(Kind!=TEXT("translation")||TranslationLineIndex+1>=TranslationLines.Num()))LastResult+=TEXT("\nREFERENCE: ")+Value(Expected);if(!Str(ExerciseData,TEXT("sample")).IsEmpty())LastResult+=TEXT("\n")+Str(ExerciseData,TEXT("sample"));}}
 else{
 bool Correct=false;
 if(Expected->Type==EJson::Number)Correct=Selected==int32(Expected->AsNumber());
 else if(!Blanks.IsEmpty()){
 if(Input&&Blanks.IsValidIndex(ActiveBlank))Blanks[ActiveBlank]=Answer;
 if(bClozeGroup){Correct=Blanks.Num()==Items.Num();for(int32 I=0;Correct&&I<Blanks.Num();I++)Correct=Normal(Blanks[I])==Normal(Value(Items[I]->AsObject()->TryGetField(TEXT("answer"))));}
 else if(Expected->Type==EJson::Array){auto Values=Expected->AsArray();Correct=Values.Num()==Blanks.Num();for(int32 I=0;Correct&&I<Blanks.Num();I++)Correct=Normal(Blanks[I])==Normal(Value(Values[I]));}
 else Correct=Normal(Blanks[0])==Normal(Value(Expected));
 }else if(Kind==TEXT("collocation")&&Matches.Contains(ItemIndex)){Correct=ChoiceBank.IsValidIndex(Selected)&&Normal(ChoiceBank[Selected])==Normal(Value(Expected));}
 else Correct=Normal(Answer)==Normal(Value(Expected));
 bAccepted=Correct;LastResult=Correct?TEXT("RESTORED · Correct"):TEXT("Not yet · Check the word form and try again");if(Correct&&!Str(Item,TEXT("explanation_zh")).IsEmpty())LastResult+=TEXT("\n")+Str(Item,TEXT("explanation_zh"));
 }
 if(Director)Director->NotifyExerciseAttempt(bAccepted);
 if(bAccepted)
 {
  Rebuild();
  ExerciseScroll->ScrollToEnd();
 }
 else if(Feedback) Feedback->SetText(FText::FromString(LastResult));
}
bool UWordQuestExerciseWidget::PersistNote(const FString& Answer){FString Path=FPaths::ProjectSavedDir()/(FPlatformMisc::GetEnvironmentVariable(TEXT("WQ_TEXTBOOK_ENGINE_QA"))==TEXT("1")?TEXT("Player/Notebook.qa.json"):TEXT("Player/Notebook.json"));FString Text;TSharedPtr<FJsonObject> Root=MakeShared<FJsonObject>();if(FFileHelper::LoadFileToString(Text,*Path)){TSharedPtr<FJsonObject> Existing;if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Existing)&&Existing)Root=Existing;else return false;}
 TArray<TSharedPtr<FJsonValue>> Notes;const TArray<TSharedPtr<FJsonValue>>* Old=nullptr;if(Root->TryGetArrayField(TEXT("notes"),Old))Notes=*Old;
 auto Note=MakeShared<FJsonObject>();Note->SetStringField(TEXT("exercise"),Str(ExerciseData,TEXT("id")));Note->SetNumberField(TEXT("item"),Items[ItemIndex]->AsObject()->GetNumberField(TEXT("n")));Note->SetStringField(TEXT("answer"),Answer);if(!TranslationLines.IsEmpty())Note->SetNumberField(TEXT("translation_line"),TranslationLineIndex+1);Note->SetStringField(TEXT("savedAt"),FDateTime::UtcNow().ToIso8601());Notes.Add(MakeShared<FJsonValueObject>(Note));Root->SetArrayField(TEXT("notes"),Notes);
 Text.Reset();FJsonSerializer::Serialize(Root,TJsonWriterFactory<>::Create(&Text));IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path),true);if(!FFileHelper::SaveStringToFile(Text,*(Path+TEXT(".tmp"))))return false;return IFileManager::Get().Move(*Path,*(Path+TEXT(".tmp")),true,true);
}
bool UWordQuestExerciseWidget::ProbeAnswer(){if(!ExerciseData||!Items.IsValidIndex(ItemIndex))return false;auto Item=Items[ItemIndex]->AsObject();auto Expected=Item->TryGetField(TEXT("answer"));FString Kind=Str(ExerciseData,TEXT("kind"));
 // Reject a wrong/empty attempt through the real submit handler before completing the question.
 if(Expected&&!Expected->IsNull()&&Expected->Type==EJson::Number){Selected=(int32(Expected->AsNumber())+1)%4;}else if(Input)Input->SetText(FText::GetEmpty());
 Submit();if(bAccepted)return false;
 if(Expected&&Expected->Type==EJson::Number)HandleAction(int32(Expected->AsNumber()));
 else if(!Blanks.IsEmpty()){if(bClozeGroup){for(int32 I=0;I<Blanks.Num();I++)Blanks[I]=Value(Items[I]->AsObject()->TryGetField(TEXT("answer")));}else if(Expected&&Expected->Type==EJson::Array){for(int32 I=0;I<Blanks.Num();I++)Blanks[I]=Value(Expected->AsArray()[I]);}else Blanks[0]=Value(Expected);if(Input)Input->SetText(FText::FromString(Blanks[ActiveBlank]));}
 else if(Input&&Kind==TEXT("word_building")){
 FString Target=Value(Expected);bool Combined=false;for(int32 I=0;I<ChoiceBank.Num()&&!Combined;I++)if(!ChoiceBank[I].StartsWith(TEXT("+"))&&Target.StartsWith(ChoiceBank[I]))for(int32 J=0;J<ChoiceBank.Num();J++)if(ChoiceBank[J]==TEXT("+")+Target.Mid(ChoiceBank[I].Len())){HandleAction(3000+I);HandleAction(3000+J);Combined=true;break;}if(!Combined)Input->SetText(FText::FromString(Target));
 }
 else if(Input)Input->SetText(FText::FromString(Expected&&!Expected->IsNull()?Value(Expected):TEXT("PIE validation note: I choose a phone-free conversation.")));
 else if(Kind==TEXT("collocation")){HandleAction(1000+ItemIndex);for(int32 I=0;I<ChoiceBank.Num();I++)if(Normal(ChoiceBank[I])==Normal(Value(Expected))){HandleAction(2000+I);break;}}
 Submit();if(bAccepted&&TranslationLines.IsValidIndex(TranslationLineIndex+1)){HandleAction(-3);return ProbeAnswer();}return bAccepted;
}
void UWordQuestExerciseWidget::SetLearningTask(const FString& Task)
{
 if(!LearningTask||Task==DisplayedLearningTask) return;
 DisplayedLearningTask=Task;
 LearningTask->SetText(FText::FromString(Task));
 if(auto* Background=LearningTask->GetParent())
  Background->SetVisibility(Task.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
}
FString UWordQuestExerciseWidget::GetExerciseLearningTask() const
{
 if(!Items.IsValidIndex(ItemIndex)) return TEXT("练习 · Esc 暂离");
 if(bAccepted) return TEXT("本题已完成 · 点「继续」\nEsc 暂离");
 const FString Kind=Str(ExerciseData,TEXT("kind"));
 const TCHAR* Instruction=TEXT("点击一个选项，再点「提交答案」");
 if(Kind==TEXT("translation")) Instruction=TEXT("把中文译成英文 · Enter 提交");
 else if(Kind==TEXT("collocation")&&!ChoiceBank.IsEmpty()) Instruction=TEXT("先选左侧短语，再选搭配 · 点「提交答案」");
 else if(!Blanks.IsEmpty()) Instruction=TEXT("选择空格并填写词形 · Enter 提交");
 else if(Input) Instruction=TEXT("点击输入框，用英文回答 · Enter 提交");
 if(bClozeGroup) return FString::Printf(TEXT("练习 · 完成 %d 个空格\n%s"),Blanks.Num(),Instruction);
 return FString::Printf(TEXT("练习 · 第 %d/%d 题\n%s"),ItemIndex-FirstItem+1,LastItem-FirstItem+1,Instruction);
}
void UWordQuestExerciseWidget::SetDissolve(float Amount){Dissolve=Amount;InvalidateLayoutAndVolatility();}
TArray<FWordQuestMemoryElement> UWordQuestExerciseWidget::WorldElements() const
{
 TArray<FWordQuestMemoryElement> Elements;
 if(!bExercise)
 {
  if(!Sentence.IsEmpty())Elements.Add({Sentence,MIN_int32,25,false});
  if(!Chinese.IsEmpty())Elements.Add({Chinese,MIN_int32,17,false});
 }
 return Elements;
}
void UWordQuestExerciseWidget::SetExercisePresentation(bool bShowExercise,bool bShowCaption)
{
 ExerciseFrame->SetVisibility(bShowExercise?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
 CaptionFrame->SetVisibility(bShowCaption&&!Sentence.IsEmpty()?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
 SetVisibility(bShowExercise?ESlateVisibility::SelfHitTestInvisible:ESlateVisibility::HitTestInvisible);
}
void UWordQuestExerciseWidget::OnAnswerCommitted(const FText& Text,ETextCommit::Type Commit)
{
 if(Commit==ETextCommit::OnEnter&&ExerciseFrame->IsVisible()) HandleAction(-2);
}
FReply UWordQuestExerciseWidget::NativeOnPreviewKeyDown(const FGeometry& Geometry,const FKeyEvent& Event)
{
 if(Event.GetKey()==EKeys::Escape&&ExerciseFrame&&ExerciseFrame->IsVisible())
 {
  HandleAction(FWordQuestArticleRoute::SuspendExerciseAction);
  return FReply::Handled();
 }
 return Super::NativeOnPreviewKeyDown(Geometry,Event);
}
void UWordQuestExerciseWidget::SetWorldAnswer(const FString& Answer){if(Input)Input->SetText(FText::FromString(Answer));}
int32 UWordQuestExerciseWidget::NativePaint(const FPaintArgs& Args,const FGeometry& Geo,const FSlateRect& Clip,FSlateWindowElementList& Elements,int32 Layer,const FWidgetStyle& Style,bool ParentEnabled)const
{
 int32 L=Super::NativePaint(Args,Geo,Clip,Elements,Layer,Style,ParentEnabled);
 const FVector2D Size=Geo.GetLocalSize(),Center(Size.X-40,40);const float Radius=11;
 TArray<FVector2D> Ring;for(int32 I=0;I<=64;I++){float A=2*PI*I/64;Ring.Add(Center+FVector2D(FMath::Cos(A),FMath::Sin(A))*Radius);}
 FSlateDrawElement::MakeLines(Elements,++L,Geo.ToPaintGeometry(),Ring,ESlateDrawEffect::None,FLinearColor(.72,.82,.84,.1),true,.7);
 TArray<FVector2D> Restored;for(int32 I=0;I<=FMath::CeilToInt(64*Completeness);I++){float A=-PI*.5+2*PI*I/64;Restored.Add(Center+FVector2D(FMath::Cos(A),FMath::Sin(A))*Radius);}
 if(Restored.Num()>1)FSlateDrawElement::MakeLines(Elements,++L,Geo.ToPaintGeometry(),Restored,ESlateDrawEffect::None,FLinearColor(.72,.82,.84,.26),true,.8);
 return L;
}

bool UWordQuestExerciseWidget::ExportResponsiveUI(int32 Width,int32 Height,const FString& Name){
 if(Width<320||Height<320||Width>4096||Height>4096||Name.Contains(TEXT(".."))||Name.Contains(TEXT("/")))return false;
 FWidgetRenderer Renderer(true,true);auto* Target=Renderer.DrawWidget(TakeWidget(),FVector2D(Width,Height));if(!Target)return false;
 FlushRenderingCommands();TArray<FColor> Pixels;if(!Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)||Pixels.Num()!=Width*Height)return false;
 TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(Width,Height,Pixels,PNG);FString Folder=FPaths::ProjectDir()/TEXT("Saved/QA/c9-exercises");IFileManager::Get().MakeDirectory(*Folder,true);return FFileHelper::SaveArrayToFile(PNG,*(Folder/(Name+TEXT(".png"))));
}
