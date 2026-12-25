#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "KnightHealthComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FKnightHealthChanged, float, NewHealth, float, MaxHealth);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FKnightDied, AActor*, Killer, AActor*, Victim);

/**
 * Plain health pool. Deliberately not using the Gameplay Ability System:
 * one component with a float is debuggable by a human who does not know Unreal.
 */
UCLASS(ClassGroup = (Knight), meta = (BlueprintSpawnableComponent))
class KNIGHTCORE_API UKnightHealthComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UKnightHealthComponent();

	virtual void BeginPlay() override;

	/** Called by the owning character once its config is loaded. */
	void InitializeFromMax(float InMaxHealth);

	/**
	 * Applies damage. Returns the damage actually dealt (0 if already dead).
	 * Author = whoever swung; may be null.
	 */
	float ApplyDamage(float Amount, AActor* Author, FVector HitDirection, float IncomingMultiplier = 1.f);

	UFUNCTION(BlueprintPure, Category = "Knight|Health")
	bool IsDead() const { return bDead; }

	UFUNCTION(BlueprintPure, Category = "Knight|Health")
	float GetHealth() const { return Health; }

	UFUNCTION(BlueprintPure, Category = "Knight|Health")
	float GetMaxHealth() const { return MaxHealth; }

	UFUNCTION(BlueprintPure, Category = "Knight|Health")
	float GetHealthFraction() const { return MaxHealth > 0.f ? Health / MaxHealth : 0.f; }

	UPROPERTY(BlueprintAssignable, Category = "Knight|Health")
	FKnightHealthChanged OnHealthChanged;

	UPROPERTY(BlueprintAssignable, Category = "Knight|Health")
	FKnightDied OnDied;

protected:
	UPROPERTY(VisibleAnywhere, Category = "Knight|Health")
	float Health = 100.f;

	UPROPERTY(VisibleAnywhere, Category = "Knight|Health")
	float MaxHealth = 100.f;

	UPROPERTY(VisibleAnywhere, Category = "Knight|Health")
	bool bDead = false;

	void HandleDeath(AActor* Killer);
};
