#include "KnightAIController.h"

#include "EngineUtils.h"
#include "KnightCharacter.h"
#include "KnightCombatComponent.h"
#include "KnightConfig.h"

AKnightAIController::AKnightAIController()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;
}

void AKnightAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	KnightPawn = Cast<AKnightCharacter>(InPawn);

	// Stagger first decisions so a spawned pack does not scan on the same frame.
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	NextScanTime = Now + FMath::FRandRange(0.f, 0.4f);
	NextAttackTime = 0.0;
}

void AKnightAIController::ScanForTarget()
{
	AKnightCharacter* Knight = KnightPawn;
	if (!Knight || Knight->IsDead())
	{
		ClearTarget();
		return;
	}

	const UKnightConfig* Cfg = Knight->GetConfig();
	const float AggroRadius = Cfg ? Cfg->AggroRadius : 1800.f;
	const FVector Origin = Knight->GetActorLocation();

	AKnightCharacter* Best = nullptr;
	float BestDistSq = FMath::Square(AggroRadius);

	for (TActorIterator<AKnightCharacter> It(GetWorld()); It; ++It)
	{
		AKnightCharacter* Candidate = *It;
		if (!Candidate || Candidate == Knight || Candidate->IsDead())
		{
			continue;
		}
		if (Candidate->GetTeam() == Knight->GetTeam())
		{
			continue;
		}

		const float DistSq = FVector::DistSquared(Origin, Candidate->GetActorLocation());
		if (DistSq < BestDistSq)
		{
			BestDistSq = DistSq;
			Best = Candidate;
		}
	}

	CurrentTarget = Best;
}

void AKnightAIController::ClearTarget()
{
	CurrentTarget = nullptr;
}

FVector AKnightAIController::ComputeSeparation() const
{
	const AKnightCharacter* Knight = KnightPawn;
	if (!Knight)
	{
		return FVector::ZeroVector;
	}

	const FVector Origin = Knight->GetActorLocation();
	const float RadiusSq = FMath::Square(160.f);
	FVector Push = FVector::ZeroVector;

	for (TActorIterator<AKnightCharacter> It(GetWorld()); It; ++It)
	{
		const AKnightCharacter* Other = *It;
		if (!Other || Other == Knight || Other->IsDead() || Other->GetTeam() != Knight->GetTeam())
		{
			continue;
		}

		FVector Away = Origin - Other->GetActorLocation();
		Away.Z = 0.f;
		const float DistSq = Away.SizeSquared();
		if (DistSq > 1.f && DistSq < RadiusSq)
		{
			Push += Away.GetSafeNormal() * (1.f - FMath::Sqrt(DistSq) / 160.f);
		}
	}

	return Push;
}

void AKnightAIController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	AKnightCharacter* Knight = KnightPawn;
	if (!Knight || Knight->IsDead() || !Knight->GetConfig() || !GetWorld())
	{
		return;
	}

	const UKnightConfig* Cfg = Knight->GetConfig();
	const double Now = GetWorld()->GetTimeSeconds();

	if (Now >= NextScanTime)
	{
		NextScanTime = Now + 0.35;
		ScanForTarget();
	}

	if (!CurrentTarget || CurrentTarget->IsDead())
	{
		ClearTarget();
		return;
	}

	FVector ToTarget = CurrentTarget->GetActorLocation() - Knight->GetActorLocation();
	ToTarget.Z = 0.f;
	const float Distance = ToTarget.Size();

	if (Distance > Cfg->GiveUpRadius)
	{
		ClearTarget();
		return;
	}

	const FVector Direction = Distance > 1.f ? (ToTarget / Distance) : Knight->GetActorForwardVector();
	UKnightCombatComponent* Combat = Knight->GetCombatComponent();

	// --- Close the distance: steer, plus a nudge away from neighbours.
	if (Distance > Cfg->AttackRange * 0.8f)
	{
		FVector Steer = Direction + ComputeSeparation() * 0.8f;
		Steer.Z = 0.f;
		if (!Steer.IsNearlyZero())
		{
			Knight->AddMovementInput(Steer.GetSafeNormal(), 1.f);
		}
		return;
	}

	// --- In range: stand still, face the target, swing on cooldown.
	if (Combat && Combat->IsAttacking())
	{
		return;
	}

	const FRotator Desired(0.f, Direction.Rotation().Yaw, 0.f);
	Knight->SetActorRotation(FMath::RInterpTo(Knight->GetActorRotation(), Desired, DeltaSeconds, 7.f));

	if (!bCanAttack || Now < NextAttackTime)
	{
		return;
	}

	// Not every enemy attacks the instant it is in range; keeps fights readable.
	if (FMath::FRand() > Cfg->AggressionChance)
	{
		NextAttackTime = Now + 0.3;
		return;
	}

	Knight->RequestAttack();
	NextAttackTime = Now + Cfg->AttackCooldown + FMath::FRandRange(0.f, Cfg->AttackCooldownJitter);
}
