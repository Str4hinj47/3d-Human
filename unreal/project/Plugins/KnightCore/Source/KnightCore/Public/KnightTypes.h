// Knight Core - shared types.
#pragma once

#include "CoreMinimal.h"
#include "KnightTypes.generated.h"

class UAnimMontage;

/** Who a knight fights for. Damage never crosses team lines. */
UENUM(BlueprintType)
enum class EKnightTeam : uint8
{
	Player	UMETA(DisplayName = "Player"),
	Enemy	UMETA(DisplayName = "Enemy")
};

/** One swing in a combo chain. Everything is tuned in the DataAsset, never in code. */
USTRUCT(BlueprintType)
struct FAttackStep
{
	GENERATED_BODY()

	/** Label used in logs, e.g. "Light1". */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack")
	FName StepName = NAME_None;

	/** Optional. If empty, the swing is driven by timers only (greybox mode). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack")
	TSoftObjectPtr<UAnimMontage> Montage;

	/** Seconds from swing start until the damage sweep happens. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "0.0"))
	float ImpactDelay = 0.26f;

	/** Total swing length. Recovery = TotalLength - ImpactDelay. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "0.05"))
	float TotalLength = 0.62f;

	/** How far the sweep reaches in front of the attacker, in cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "10.0"))
	float Reach = 200.f;

	/** Half-angle of the swing arc in degrees. 90 = a 180 degree frontal arc. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "1.0", ClampMax = "180.0"))
	float HalfAngleDegrees = 75.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "0.0"))
	float Damage = 18.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "0.0"))
	float StaminaCost = 14.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack", meta = (ClampMin = "0.0"))
	float KnockbackImpulse = 260.f;

	/** If true, an attack input during recovery continues the chain instead of restarting it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Attack")
	bool bChainable = true;
};

/** Which combo step a target was hit by, so hit reactions can differ later. */
UENUM(BlueprintType)
enum class EKnightHitResult : uint8
{
	Miss		UMETA(DisplayName = "Miss"),
	Hit			UMETA(DisplayName = "Hit"),
	Killed		UMETA(DisplayName = "Killed"),
	Blocked		UMETA(DisplayName = "Blocked")
};
