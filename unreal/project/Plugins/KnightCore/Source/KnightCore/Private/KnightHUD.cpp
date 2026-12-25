#include "KnightHUD.h"

#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "KnightCharacter.h"
#include "KnightCombatComponent.h"
#include "KnightHealthComponent.h"

void AKnightHUD::DrawBar(float X, float Y, float Width, float Height, float Fraction,
	const FLinearColor& FillColor, const FString& LabelText)
{
	const float Clamped = FMath::Clamp(Fraction, 0.f, 1.f);

	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), X - 2.f, Y - 2.f, Width + 4.f, Height + 4.f);
	DrawRect(FLinearColor(0.12f, 0.12f, 0.14f, 0.9f), X, Y, Width, Height);
	DrawRect(FillColor, X, Y, Width * Clamped, Height);

	if (!LabelText.IsEmpty() && GEngine)
	{
		DrawText(LabelText, FLinearColor::White, X, Y - 17.f, GEngine->GetSmallFont(), 1.f, false);
	}
}

void AKnightHUD::DrawHUD()
{
	Super::DrawHUD();

	APlayerController* PC = GetOwningPlayerController();
	if (!PC || !Canvas)
	{
		return;
	}

	AKnightCharacter* Knight = Cast<AKnightCharacter>(PC->GetPawn());
	if (!Knight)
	{
		return;
	}

	const float ScreenW = Canvas->ClipX;
	const float ScreenH = Canvas->ClipY;
	const float BarX = 40.f;
	const float BarW = 280.f;
	const float BarH = 16.f;

	float Y = ScreenH - 110.f;

	if (UKnightHealthComponent* Health = Knight->GetHealthComponent())
	{
		const FLinearColor Color = Health->GetHealthFraction() > 0.3f
			? FLinearColor(0.62f, 0.10f, 0.12f, 0.95f)
			: FLinearColor(0.95f, 0.20f, 0.15f, 0.95f);
		DrawBar(BarX, Y, BarW, BarH, Health->GetHealthFraction(), Color,
			FString::Printf(TEXT("Health  %.0f / %.0f"), Health->GetHealth(), Health->GetMaxHealth()));
	}
	Y += 34.f;

	if (UKnightCombatComponent* Combat = Knight->GetCombatComponent())
	{
		const bool bLow = Combat->GetStaminaFraction() < 0.25f;
		const FLinearColor Color = bLow
			? FLinearColor(0.85f, 0.55f, 0.10f, 0.95f)
			: FLinearColor(0.20f, 0.55f, 0.30f, 0.95f);
		DrawBar(BarX, Y, BarW, BarH, Combat->GetStaminaFraction(), Color,
			FString::Printf(TEXT("Stamina   swing %d"), Combat->GetCurrentStepIndex() + 1));
	}

	// Enemy count, so "am I winning" is visible without a quest system.
	int32 EnemiesAlive = 0;
	for (TActorIterator<AKnightCharacter> It(GetWorld()); It; ++It)
	{
		if (It->GetTeam() == EKnightTeam::Enemy && !It->IsDead())
		{
			++EnemiesAlive;
		}
	}

	if (GEngine)
	{
		DrawText(FString::Printf(TEXT("Enemies left: %d"), EnemiesAlive), FLinearColor(0.9f, 0.9f, 0.9f),
			BarX, Y + 40.f, GEngine->GetSmallFont(), 1.f, false);
	}

	if (Knight->IsDead())
	{
		const FString Dead = TEXT("You died.  Esc > Restart?  (PIE: press Stop, then Play)");
		float TextW = 0.f, TextH = 0.f;
		GetTextSize(Dead, TextW, TextH, GEngine ? GEngine->GetMediumFont() : nullptr, 1.f);
		DrawText(Dead, FLinearColor(0.95f, 0.15f, 0.15f),
			(ScreenW - TextW) * 0.5f, ScreenH * 0.45f, GEngine ? GEngine->GetMediumFont() : nullptr, 1.f, false);
	}
}
