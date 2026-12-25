#include "KnightGameMode.h"

#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "KnightCharacter.h"
#include "KnightHUD.h"

AKnightGameMode::AKnightGameMode()
{
	DefaultPawnClass = AKnightCharacter::StaticClass();
	PlayerControllerClass = APlayerController::StaticClass();
	HUDClass = AKnightHUD::StaticClass();
}

void AKnightGameMode::BeginPlay()
{
	Super::BeginPlay();

	int32 EnemyCount = 0;
	for (TActorIterator<AKnightCharacter> It(GetWorld()); It; ++It)
	{
		if (It->GetTeam() == EKnightTeam::Enemy && !It->IsDead())
		{
			++EnemyCount;
		}
	}

	UE_LOG(LogTemp, Warning, TEXT("[Knight] GameMode up. Enemies alive in level: %d. "
		"Left mouse = attack, WASD = move, Space = jump. Console: knight.DebugDraw 0 to hide sweeps."),
		EnemyCount);
}
