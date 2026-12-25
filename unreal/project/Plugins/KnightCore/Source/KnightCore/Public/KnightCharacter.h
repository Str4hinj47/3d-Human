#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "KnightTypes.h"
#include "KnightCharacter.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UStaticMeshComponent;
class UKnightConfig;
class UKnightCombatComponent;
class UKnightHealthComponent;

/**
 * The knight. One class serves the player, trash mobs and the boss; the only
 * difference is which UKnightConfig DataAsset is assigned and who possesses it.
 */
UCLASS(Blueprintable)
class KNIGHTCORE_API AKnightCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AKnightCharacter();

	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	// ---- Config -------------------------------------------------------------
	/** Tuning asset. Set on placed instances by the Python builder. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Knight")
	TObjectPtr<UKnightConfig> Config;

	/** Used when Config is null (the player pawn is spawned by the GameMode without overrides). */
	UPROPERTY(EditDefaultsOnly, Category = "Knight")
	FSoftObjectPath FallbackConfigPath;

	UFUNCTION(BlueprintPure, Category = "Knight")
	UKnightConfig* GetConfig() const { return Config; }

	// ---- Components ---------------------------------------------------------
	UFUNCTION(BlueprintPure, Category = "Knight")
	UKnightHealthComponent* GetHealthComponent() const { return Health; }

	UFUNCTION(BlueprintPure, Category = "Knight")
	UKnightCombatComponent* GetCombatComponent() const { return Combat; }

	// ---- State --------------------------------------------------------------
	UFUNCTION(BlueprintCallable, Category = "Knight")
	void RequestAttack();

	UFUNCTION(BlueprintPure, Category = "Knight")
	EKnightTeam GetTeam() const;

	UFUNCTION(BlueprintPure, Category = "Knight")
	bool IsDead() const;

	UFUNCTION(BlueprintPure, Category = "Knight")
	float GetIncomingDamageMultiplier() const;

	/** Hook for i-frames / dodges later. Always true for now. */
	UFUNCTION(BlueprintPure, Category = "Knight")
	bool CanBeHitBy(AActor* Attacker) const;

	/** Called by the health component. Not an engine override on purpose. */
	void OnKilled(AActor* Killer);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<UKnightHealthComponent> Health;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<UKnightCombatComponent> Combat;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<USpringArmComponent> CameraBoom;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<UCameraComponent> FollowCamera;

	/** Greybox body, shown only when no skeletal mesh is assigned. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<UStaticMeshComponent> PlaceholderBody;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<UStaticMeshComponent> PlaceholderHead;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Knight")
	TObjectPtr<UStaticMeshComponent> WeaponMesh;

	void ApplyConfig();
	void AttachWeapon();
	void SetUpPlayerOrAI();

	// Input handlers
	void Input_MoveForward(float Value);
	void Input_MoveRight(float Value);
	void Input_AttackPressed();
	void Input_JumpPressed();

	/** True once ApplyConfig ran, so we never apply twice. */
	bool bConfigApplied = false;
};
