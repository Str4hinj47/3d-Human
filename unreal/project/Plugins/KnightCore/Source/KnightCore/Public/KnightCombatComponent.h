#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "KnightTypes.h"
#include "KnightCombatComponent.generated.h"

class UKnightConfig;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FKnightAttackStarted, int32, StepIndex, FAttackStep, Step);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FKnightAttackFinished, int32, FinalStepIndex);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FKnightStaminaChanged, float, StaminaFraction);

/**
 * Turns input into swings. Timers own the state machine (not anim notifies),
 * so combat is fully playable with zero animation assets - the greybox milestone -
 * and animation later just syncs to the same timings.
 */
UCLASS(ClassGroup = (Knight), meta = (BlueprintSpawnableComponent))
class KNIGHTCORE_API UKnightCombatComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UKnightCombatComponent();

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Called by the owning character once its config is loaded. */
	void Configure(const UKnightConfig* InConfig);

	/** Start a swing if idle, or buffer it if the chain window is open. Always safe to call. */
	UFUNCTION(BlueprintCallable, Category = "Knight|Combat")
	void RequestAttack();

	/** Immediately starts step 0 if possible. Returns true if a swing actually began. */
	bool TryStartAttack();

	UFUNCTION(BlueprintPure, Category = "Knight|Combat")
	bool IsAttacking() const { return bAttacking; }

	UFUNCTION(BlueprintPure, Category = "Knight|Combat")
	float GetStamina() const { return Stamina; }

	UFUNCTION(BlueprintPure, Category = "Knight|Combat")
	float GetStaminaFraction() const;

	UFUNCTION(BlueprintPure, Category = "Knight|Combat")
	int32 GetCurrentStepIndex() const { return StepIndex; }

	/** Stops everything (used on death). */
	UFUNCTION(BlueprintCallable, Category = "Knight|Combat")
	void StopCombat();

	UPROPERTY(BlueprintAssignable, Category = "Knight|Combat")
	FKnightAttackStarted OnAttackStarted;

	UPROPERTY(BlueprintAssignable, Category = "Knight|Combat")
	FKnightAttackFinished OnAttackFinished;

	UPROPERTY(BlueprintAssignable, Category = "Knight|Combat")
	FKnightStaminaChanged OnStaminaChanged;

protected:
	void BeginStep(int32 Index);
	void DoImpact(const FAttackStep& Step);
	void FinishStep();
	void ConsumeStamina(float Amount);
	void RegenStamina(float DeltaTime);
	class AKnightCharacter* GetKnightOwner() const;

	TWeakObjectPtr<const UKnightConfig> Config;

	UPROPERTY(VisibleAnywhere, Category = "Knight|Combat")
	float Stamina = 100.f;

	UPROPERTY(VisibleAnywhere, Category = "Knight|Combat")
	int32 StepIndex = 0;

	UPROPERTY(VisibleAnywhere, Category = "Knight|Combat")
	bool bAttacking = false;

	// Absolute world seconds for the current swing.
	double StepStartTime = 0.0;
	double ImpactTime = 0.0;
	double StepEndTime = 0.0;

	bool bImpactDone = false;
	bool bQueuedInput = false;
	double QueuedInputTime = 0.0;
	double LastStaminaSpendTime = 0.0;
	double LastAttackEndTime = 0.0;
};
