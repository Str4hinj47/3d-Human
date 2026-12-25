#include "KnightHealthComponent.h"

#include "KnightCharacter.h"

UKnightHealthComponent::UKnightHealthComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UKnightHealthComponent::BeginPlay()
{
	Super::BeginPlay();

	// If nobody configured us yet (no DataAsset found), start at a sane full pool.
	if (MaxHealth <= 0.f)
	{
		MaxHealth = 100.f;
	}
	Health = FMath::Clamp(Health <= 0.f ? MaxHealth : Health, 0.f, MaxHealth);
}

void UKnightHealthComponent::InitializeFromMax(float InMaxHealth)
{
	MaxHealth = FMath::Max(1.f, InMaxHealth);
	Health = MaxHealth;
	bDead = false;
	OnHealthChanged.Broadcast(Health, MaxHealth);
}

float UKnightHealthComponent::ApplyDamage(float Amount, AActor* Author, FVector HitDirection, float IncomingMultiplier)
{
	if (bDead || Amount <= 0.f)
	{
		return 0.f;
	}

	const float Final = Amount * FMath::Max(0.f, IncomingMultiplier);
	const float ActuallyDealt = FMath::Min(Health, Final);

	Health = FMath::Clamp(Health - Final, 0.f, MaxHealth);
	OnHealthChanged.Broadcast(Health, MaxHealth);

	UE_LOG(LogTemp, Log, TEXT("[Knight] %s took %.1f damage from %s (%.1f / %.1f hp left)"),
		*GetNameSafe(GetOwner()), ActuallyDealt, *GetNameSafe(Author), Health, MaxHealth);

	if (Health <= 0.f)
	{
		HandleDeath(Author);
	}

	return ActuallyDealt;
}

void UKnightHealthComponent::HandleDeath(AActor* Killer)
{
	if (bDead)
	{
		return;
	}
	bDead = true;

	OnDied.Broadcast(Killer, GetOwner());

	if (AKnightCharacter* Knight = Cast<AKnightCharacter>(GetOwner()))
	{
		Knight->OnKilled(Killer);
	}
}
