#pragma once

#include "Fonts/CompositeFont.h"
#include "HAL/PlatformMisc.h"
#include "Misc/Paths.h"
#include "Styling/CoreStyle.h"

inline FSlateFontInfo WordQuestWorldTextFont(int32 Size)
{
	static const FString FontPath = []()
	{
#if PLATFORM_WINDOWS
		const FString WindowsDir = FPlatformMisc::GetEnvironmentVariable(TEXT("WINDIR"));
		return WindowsDir.IsEmpty() ? FString() : WindowsDir / TEXT("Fonts/msyh.ttc");
#elif PLATFORM_MAC
		return FString(TEXT("/System/Library/Fonts/STHeiti Medium.ttc"));
#else
		return FString();
#endif
	}();

	static const TSharedPtr<const FCompositeFont> Typeface = []() -> TSharedPtr<const FCompositeFont>
	{
		if (FontPath.IsEmpty() || !FPaths::FileExists(FontPath))
		{
			return nullptr;
		}
		return MakeShared<FCompositeFont>(TEXT("Regular"), FontPath, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	}();

	if (Typeface)
	{
		return FSlateFontInfo(Typeface, Size);
	}
	return FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), Size);
}
