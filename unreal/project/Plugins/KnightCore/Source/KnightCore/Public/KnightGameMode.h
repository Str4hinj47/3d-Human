#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "KnightGameMode.generated.h"

/**
 * Spawns the player knight. Referenced from DefaultEngine.ini as
 * /Script/KnightCore.KnightGameMode - the Python wire step writes that line.
 */
UCLASS()
class KNIGHTCORE_API AKnightGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AKnightGameMode();

	virtual void BeginPlay() override;
};
