#include "KnightCombatComponent.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Components/SkeletalMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "KnightCharacter.h"
#include "KnightConfig.h"
#include "KnightHealthComponent.h"

static TAutoConsoleVariable<int32> CVarKnightDebugDraw(
	TEXT("knight.DebugDraw"),
	1,
	TEXT("1 = draw the melee sweep arc and hit spheres. 0 = off."),
	ECVF_Cheat);

UKnightCombatComponent::UKnightCombatComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void UKnightCombatComponent::BeginPlay()
{
	Super::BeginPlay();

	if (!Config.IsValid())
	{
		// Fallback so the pawn still works if the DataAsset failed to load.
		Stamina = 100.f;
	}
}

void UKnightCombatComponent::Configure(const UKnightConfig* InConfig)
{
	Config = InConfig;

	if (const UKnightConfig* Cfg = Config.Get())
	{
		Stamina = FMath::Max(1.f, Cfg->MaxStamina);
		StepIndex = 0;
		bAttacking = false;
		bQueuedInput = false;
		OnStaminaChanged.Broadcast(GetStaminaFraction());
	}
}

AKnightCharacter* UKnightCombatComponent::GetKnightOwner() const
{
	return Cast<AKnightCharacter>(GetOwner());
}

float UKnightCombatComponent::GetStaminaFraction() const
{
	const UKnightConfig* Cfg = Config.Get();
	const float Max = Cfg ? FMath::Max(1.f, Cfg->MaxStamina) : 100.f;
	return FMath::Clamp(Stamina / Max, 0.f, 1.f);
}

void UKnightCombatComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	const UKnightConfig* Cfg = Config.Get();
	if (!Cfg || !GetOwner() || GetOwner()->IsActorBeingDestroyed())
	{
		return;
	}

	AKnightCharacter* Knight = GetKnightOwner();
	if (!Knight || Knight->IsDead())
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();

	if (bAttacking)
	{
		if (!bImpactDone && Now >= ImpactTime && Cfg->Combo.IsValidIndex(StepIndex))
		{
			DoImpact(Cfg->Combo[StepIndex]);
		}

		if (Now >= StepEndTime)
		{
			FinishStep();
		}
	}
	else
	{
		// Idle long enough: the chain resets, so the next input is a fresh first swing.
		if (StepIndex != 0 && (Now - LastAttackEndTime) > Cfg->ComboResetSeconds)
		{
			StepIndex = 0;
		}

		// A buffered input that never found a window is dropped after the buffer expires.
		if (bQueuedInput && (Now - QueuedInputTime) > Cfg->InputBufferSeconds)
		{
			bQueuedInput = false;
		}
	}

	RegenStamina(DeltaTime);
}

void UKnightCombatComponent::RequestAttack()
{
	const UKnightConfig* Cfg = Config.Get();
	if (!Cfg)
	{
		return;
	}

	if (!bAttacking)
	{
		TryStartAttack();
		return;
	}

	// Mid-swing: remember the press. It is only used if the chain window has opened by then.
	bQueuedInput = true;
	QueuedInputTime = GetWorld()->GetTimeSeconds();
}

bool UKnightCombatComponent::TryStartAttack()
{
	const UKnightConfig* Cfg = Config.Get();
	if (!Cfg || bAttacking || !Cfg->Combo.IsValidIndex(StepIndex))
	{
		return false;
	}

	AKnightCharacter* Knight = GetKnightOwner();
	if (!Knight || Knight->IsDead())
	{
		return false;
	}

	const FAttackStep& Step = Cfg->Combo[StepIndex];
	if (Stamina < FMath::Max(Cfg->MinStaminaToAttack, Step.StaminaCost))
	{
		// Too tired. Silently refuse: the UI shows the stamina bar going red instead.
		return false;
	}

	BeginStep(StepIndex);
	return true;
}

void UKnightCombatComponent::BeginStep(int32 Index)
{
	const UKnightConfig* Cfg = Config.Get();
	if (!Cfg || !Cfg->Combo.IsValidIndex(Index))
	{
		return;
	}

	const FAttackStep& Step = Cfg->Combo[Index];
	StepIndex = Index;
	bAttacking = true;
	bImpactDone = false;
	bQueuedInput = false;

	const double Now = GetWorld()->GetTimeSeconds();
	StepStartTime = Now;
	ImpactTime = Now + FMath::Clamp(Step.ImpactDelay, 0.f, Step.TotalLength);
	StepEndTime = Now + FMath::Max(0.05f, Step.TotalLength);

	ConsumeStamina(Step.StaminaCost);

	// Face where the camera points when the swing starts, so attacks follow intent.
	// Player only: an AI controller's control rotation is always zero, which would snap
	// every enemy to face world +X. The AI already turns to face its target before swinging.
	if (AKnightCharacter* Knight = GetKnightOwner())
	{
		if (APlayerController* PC = Cast<APlayerController>(Knight->GetController()))
		{
			Knight->SetActorRotation(FRotator(0.f, PC->GetControlRotation().Yaw, 0.f));
		}
	}

	// Animation is optional: if a montage exists, play it at a rate that matches our timing.
	if (UAnimMontage* Montage = Step.Montage.LoadSynchronous())
	{
		if (AKnightCharacter* K = GetKnightOwner())
		{
			if (USkeletalMeshComponent* SkelMesh = K->GetMesh())
			{
				if (UAnimInstance* AnimInst = SkelMesh->GetAnimInstance())
				{
					const float MontageLength = FMath::Max(0.01f, Montage->GetPlayLength());
					const float Rate = MontageLength / FMath::Max(0.05f, Step.TotalLength);
					AnimInst->Montage_Play(Montage, Rate);
				}
			}
		}
	}

	OnAttackStarted.Broadcast(StepIndex, Step);
}

void UKnightCombatComponent::DoImpact(const FAttackStep& Step)
{
	bImpactDone = true;

	AKnightCharacter* Knight = GetKnightOwner();
	UWorld* World = GetWorld();
	if (!Knight || !World)
	{
		return;
	}

	const FVector Origin = Knight->GetActorLocation();
	const FVector Forward = Knight->GetActorForwardVector();

	const float Reach = FMath::Max(20.f, Step.Reach);
	const float CosHalfAngle = FMath::Cos(FMath::DegreesToRadians(FMath::Clamp(Step.HalfAngleDegrees, 1.f, 180.f)));
	const bool bDebug = CVarKnightDebugDraw.GetValueOnGameThread() != 0;

	if (bDebug)
	{
		const FVector SweepCenter = Origin + Forward * (Reach * 0.5f) + FVector(0.f, 0.f, 10.f);
		DrawDebugSphere(World, SweepCenter, Reach * 0.5f, 12, FColor::Silver, false, 0.6f, 0, 1.f);
		DrawDebugLine(World, Origin, SweepCenter, FColor::Silver, false, 0.6f, 0, 2.f);
	}

	// Deliberately not a physics overlap query: distance + facing angle needs no collision
	// channels, no object types and no overlap-event flags, so it cannot silently miss.
	int32 Hits = 0;
	for (TActorIterator<AKnightCharacter> It(World); It; ++It)
	{
		AKnightCharacter* Target = *It;
		if (!Target || Target == Knight || Target->IsDead())
		{
			continue;
		}
		if (Target->GetTeam() == Knight->GetTeam() || !Target->CanBeHitBy(Knight))
		{
			continue;
		}

		FVector ToTarget = Target->GetActorLocation() - Origin;
		const float VerticalGap = FMath::Abs(ToTarget.Z);
		ToTarget.Z = 0.f;
		const float Distance = ToTarget.Size();

		// +40cm accounts for the target capsule radius; 150cm vertical tolerance covers the dais.
		if (Distance > Reach + 40.f || VerticalGap > 150.f)
		{
			continue;
		}

		const FVector Direction = Distance > 1.f ? (ToTarget / Distance) : Forward;
		if (Distance > 1.f && FVector::DotProduct(Direction, Forward) < CosHalfAngle)
		{
			continue;
		}

		if (UKnightHealthComponent* TargetHealth = Target->GetHealthComponent())
		{
			TargetHealth->ApplyDamage(Step.Damage, Knight, Direction, Target->GetIncomingDamageMultiplier());
		}

		if (Step.KnockbackImpulse > 0.f)
		{
			Target->LaunchCharacter(Direction * Step.KnockbackImpulse + FVector(0.f, 0.f, 40.f), true, false);
		}

		if (bDebug)
		{
			DrawDebugSphere(World, Target->GetActorLocation(), 45.f, 8, FColor::Red, false, 1.2f, 0, 3.f);
		}

		++Hits;
		UE_LOG(LogTemp, Log, TEXT("[Knight] %s step %d hit %s"), *GetNameSafe(Knight), StepIndex, *GetNameSafe(Target));
	}

	if (bDebug && Hits == 0)
	{
		DrawDebugString(World, Origin + FVector(0.f, 0.f, 110.f), TEXT("whiff"), nullptr, FColor::Yellow, 0.8f);
	}
}

void UKnightCombatComponent::FinishStep()
{
	const UKnightConfig* Cfg = Config.Get();
	if (!Cfg)
	{
		bAttacking = false;
		return;
	}

	const bool bChain = bQueuedInput && Cfg->Combo.IsValidIndex(StepIndex) && Cfg->Combo[StepIndex].bChainable;
	const int32 FinishedStep = StepIndex;
	bAttacking = false;
	bQueuedInput = false;
	LastAttackEndTime = GetWorld()->GetTimeSeconds();

	OnAttackFinished.Broadcast(FinishedStep);

	if (bChain)
	{
		StepIndex = (StepIndex + 1) % FMath::Max(1, Cfg->Combo.Num());
		TryStartAttack();
	}
}

void UKnightCombatComponent::StopCombat()
{
	bAttacking = false;
	bQueuedInput = false;
	bImpactDone = false;
	StepIndex = 0;

	if (AKnightCharacter* K = GetKnightOwner())
	{
		if (USkeletalMeshComponent* SkelMesh = K->GetMesh())
		{
			if (UAnimInstance* AnimInst = SkelMesh->GetAnimInstance())
			{
				AnimInst->Montage_Stop(0.15f);
			}
		}
	}
}

void UKnightCombatComponent::ConsumeStamina(float Amount)
{
	const UKnightConfig* Cfg = Config.Get();
	const float Max = Cfg ? FMath::Max(1.f, Cfg->MaxStamina) : 100.f;

	Stamina = FMath::Clamp(Stamina - Amount, 0.f, Max);
	LastStaminaSpendTime = GetWorld()->GetTimeSeconds();
	OnStaminaChanged.Broadcast(GetStaminaFraction());
}

void UKnightCombatComponent::RegenStamina(float DeltaTime)
{
	const UKnightConfig* Cfg = Config.Get();
	if (!Cfg || Cfg->StaminaRegenPerSecond <= 0.f)
	{
		return;
	}

	const float Max = FMath::Max(1.f, Cfg->MaxStamina);
	if (Stamina >= Max)
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if ((Now - LastStaminaSpendTime) < Cfg->StaminaRegenDelay)
	{
		return;
	}

	Stamina = FMath::Min(Max, Stamina + Cfg->StaminaRegenPerSecond * DeltaTime);
	OnStaminaChanged.Broadcast(GetStaminaFraction());
}
