#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "KnightAIController.generated.h"

class AKnightCharacter;

/**
 * Hand-written enemy brain. No Behavior Tree, no Blackboard, and - deliberately - no
 * navigation mesh: movement is plain steering input.
 *
 * Why no navmesh: a NavMeshBoundsVolume spawned from a script gets no brush geometry, so
 * navigation silently never builds and every enemy stands still. Confirmed as a long-standing
 * engine limitation, not something a script can fix. A convex courtyard does not need
 * pathfinding, so the whole failure mode is removed instead of worked around.
 */
UCLASS()
class KNIGHTCORE_API AKnightAIController : public AAIController
{
	GENERATED_BODY()

public:
	AKnightAIController();

	virtual void OnPossess(APawn* InPawn) override;
	virtual void Tick(float DeltaSeconds) override;

	/** Turn off to make this enemy a training dummy that never swings. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Knight AI")
	bool bCanAttack = true;

protected:
	void ScanForTarget();
	void ClearTarget();

	/** Push away from same-team neighbours so a pack does not converge on one point. */
	FVector ComputeSeparation() const;

	UPROPERTY()
	TObjectPtr<AKnightCharacter> KnightPawn;

	UPROPERTY()
	TObjectPtr<AKnightCharacter> CurrentTarget;

	double NextScanTime = 0.0;
	double NextAttackTime = 0.0;
};
