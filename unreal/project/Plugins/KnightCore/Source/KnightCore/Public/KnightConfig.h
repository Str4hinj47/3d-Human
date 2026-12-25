// Knight Core - the single tuning asset. The Python builder writes these, the C++ only reads them.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "KnightTypes.h"
#include "KnightConfig.generated.h"

class USkeletalMesh;
class UStaticMesh;
class UAnimInstance;

/**
 * Every number that decides how a knight feels. One instance per class of enemy:
 * DA_Player, DA_Enemy, DA_Boss. Nothing gameplay-relevant is hardcoded in C++.
 */
UCLASS(BlueprintType)
class KNIGHTCORE_API UKnightConfig : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	// ---- Identity -----------------------------------------------------------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
	EKnightTeam Team = EKnightTeam::Enemy;

	/** Bosses get a health bar and are not counted as trash mobs. Used by the AI/UI later. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
	bool bIsBoss = false;

	// ---- Visuals (all optional: unresolved slots fall back to a greybox placeholder) ----
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visuals")
	TSoftObjectPtr<USkeletalMesh> Mesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visuals")
	TSoftClassPtr<UAnimInstance> AnimClass;

	/** Held in the right hand. Defaults to an engine cube, i.e. a grey box sword. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visuals")
	TSoftObjectPtr<UStaticMesh> WeaponMesh;

	/**
	 * Offset applied to the skeletal mesh so UE5-mannequin/Mixamo skeletons line up with the
	 * capsule. Defaults match the UE5 mannequin; change per asset in the DataAsset, not in code.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visuals")
	FVector MeshRelativeLocation = FVector(0.f, 0.f, -88.f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visuals")
	FRotator MeshRelativeRotation = FRotator(0.f, -90.f, 0.f);

	/** Socket the weapon attaches to; falls back to the placeholder hand if missing. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visuals")
	FName WeaponSocketName = TEXT("hand_r");

	// ---- Vitality -----------------------------------------------------------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vitality", meta = (ClampMin = "1.0"))
	float MaxHealth = 120.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vitality", meta = (ClampMin = "0.0"))
	float MaxStamina = 100.f;

	/** Stamina per second once regen starts. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vitality", meta = (ClampMin = "0.0"))
	float StaminaRegenPerSecond = 22.f;

	/** Seconds of no spending before stamina starts coming back. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vitality", meta = (ClampMin = "0.0"))
	float StaminaRegenDelay = 0.75f;

	/** Below this, attacks are refused. Prevents "empty tank" spam. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vitality", meta = (ClampMin = "0.0"))
	float MinStaminaToAttack = 5.f;

	// ---- Locomotion ---------------------------------------------------------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Locomotion", meta = (ClampMin = "0.0"))
	float WalkSpeed = 420.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Locomotion", meta = (ClampMin = "0.0"))
	float RotationRateDegreesPerSecond = 540.f;

	// ---- Combat -------------------------------------------------------------
	/** The full chain. Index 0 is the first swing. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Combat")
	TArray<FAttackStep> Combo;

	/** How long an input is remembered while locked in recovery, in seconds. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Combat", meta = (ClampMin = "0.0"))
	float InputBufferSeconds = 0.35f;

	/** Idle time after a swing before the chain drops back to step 0. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Combat", meta = (ClampMin = "0.05"))
	float ComboResetSeconds = 1.1f;

	/** Multiplier applied to damage taken. Boss = 0.6, trash = 1.0. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Combat", meta = (ClampMin = "0.0"))
	float IncomingDamageMultiplier = 1.f;

	// ---- AI (ignored for the player pawn) -----------------------------------
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "AI", meta = (ClampMin = "0.0"))
	float AggroRadius = 1800.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "AI", meta = (ClampMin = "0.0"))
	float GiveUpRadius = 3200.f;

	/** Distance at which the AI commits to a swing. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "AI", meta = (ClampMin = "0.0"))
	float AttackRange = 190.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "AI", meta = (ClampMin = "0.0"))
	float AttackCooldown = 1.35f;

	/** Random +/- seconds added to the cooldown so a pack of enemies does not swing in unison. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "AI", meta = (ClampMin = "0.0"))
	float AttackCooldownJitter = 0.45f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "AI", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float AggressionChance = 0.7f;
};
