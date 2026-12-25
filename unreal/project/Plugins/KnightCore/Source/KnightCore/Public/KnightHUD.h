#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "KnightHUD.generated.h"

/**
 * Canvas-only HUD: health, stamina, current combo step, enemies left.
 * No UMG widget assets, so nothing here can break when the project has no UI content.
 */
UCLASS()
class KNIGHTCORE_API AKnightHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

protected:
	void DrawBar(float X, float Y, float Width, float Height, float Fraction,
		const FLinearColor& FillColor, const FString& LabelText);
};
