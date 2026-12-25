#include "KnightCharacter.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "KnightAIController.h"
#include "KnightCombatComponent.h"
#include "KnightConfig.h"
#include "KnightHealthComponent.h"
#include "UObject/ConstructorHelpers.h"

AKnightCharacter::AKnightCharacter()
{
	PrimaryActorTick.bCanEverTick = false;

	GetCapsuleComponent()->InitCapsuleSize(38.f, 88.f);

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0.f, 540.f, 0.f);
	Move->MaxWalkSpeed = 420.f;
	Move->JumpZVelocity = 480.f;
	Move->AirControl = 0.25f;
	Move->BrakingDecelerationWalking = 1800.f;

	// We spawn and possess the AI controller by hand, so the engine must not do it for us.
	AutoPossessAI = EAutoPossessAI::Disabled;
	AIControllerClass = nullptr;

	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	CameraBoom->TargetArmLength = 340.f;
	CameraBoom->bUsePawnControlRotation = true;
	CameraBoom->SocketOffset = FVector(0.f, 45.f, 70.f);

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	FollowCamera->bUsePawnControlRotation = false;

	// ---- Greybox visuals: visible with zero art assets, hidden once a real mesh is assigned.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereMesh(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));

	PlaceholderBody = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PlaceholderBody"));
	PlaceholderBody->SetupAttachment(RootComponent);
	PlaceholderBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PlaceholderBody->SetRelativeScale3D(FVector(0.55f, 0.55f, 1.72f));
	if (CylinderMesh.Succeeded())
	{
		PlaceholderBody->SetStaticMesh(CylinderMesh.Object);
	}

	PlaceholderHead = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PlaceholderHead"));
	PlaceholderHead->SetupAttachment(RootComponent);
	PlaceholderHead->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PlaceholderHead->SetRelativeLocation(FVector(0.f, 0.f, 74.f));
	PlaceholderHead->SetRelativeScale3D(FVector(0.42f, 0.42f, 0.42f));
	if (SphereMesh.Succeeded())
	{
		PlaceholderHead->SetStaticMesh(SphereMesh.Object);
	}

	WeaponMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WeaponMesh"));
	WeaponMesh->SetupAttachment(PlaceholderBody);
	WeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WeaponMesh->SetRelativeLocation(FVector(0.f, 32.f, 30.f));
	WeaponMesh->SetRelativeRotation(FRotator(0.f, 0.f, 18.f));
	WeaponMesh->SetRelativeScale3D(FVector(0.07f, 0.07f, 1.0f));
	if (CubeMesh.Succeeded())
	{
		WeaponMesh->SetStaticMesh(CubeMesh.Object);
	}

	Health = CreateDefaultSubobject<UKnightHealthComponent>(TEXT("Health"));
	Combat = CreateDefaultSubobject<UKnightCombatComponent>(TEXT("Combat"));

	FallbackConfigPath = FSoftObjectPath(TEXT("/Game/Knight/DA_Player.DA_Player"));
}

void AKnightCharacter::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	ApplyConfig();
}

void AKnightCharacter::BeginPlay()
{
	Super::BeginPlay();

	AttachWeapon();
	SetUpPlayerOrAI();
}

void AKnightCharacter::ApplyConfig()
{
	if (bConfigApplied)
	{
		return;
	}

	if (!Config && !FallbackConfigPath.IsNull())
	{
		Config = Cast<UKnightConfig>(FallbackConfigPath.TryLoad());
	}

	if (!Config)
	{
		UE_LOG(LogTemp, Warning, TEXT("[Knight] %s has no KnightConfig. Using engine defaults; "
			"run the Python builder to create /Game/Knight/DA_Player."), *GetName());
		return;
	}

	bConfigApplied = true;

	// --- Stats
	GetCharacterMovement()->MaxWalkSpeed = Config->WalkSpeed;
	GetCharacterMovement()->RotationRate = FRotator(0.f, Config->RotationRateDegreesPerSecond, 0.f);

	if (Health)
	{
		Health->InitializeFromMax(Config->MaxHealth);
	}
	if (Combat)
	{
		Combat->Configure(Config);
	}

	// --- Who am I
	const bool bPlayer = Config->Team == EKnightTeam::Player;
	bUseControllerRotationYaw = bPlayer;
	GetCharacterMovement()->bOrientRotationToMovement = !bPlayer;

	if (CameraBoom)
	{
		CameraBoom->SetActive(bPlayer);
	}
	if (FollowCamera)
	{
		FollowCamera->SetActive(bPlayer);
	}

	// --- Visuals
	USkeletalMesh* Mesh = Config->Mesh.LoadSynchronous();
	if (Mesh)
	{
		GetMesh()->SetSkeletalMesh(Mesh);
		GetMesh()->SetRelativeLocation(Config->MeshRelativeLocation);
		GetMesh()->SetRelativeRotation(Config->MeshRelativeRotation);

		if (UClass* AnimClass = Config->AnimClass.LoadSynchronous())
		{
			GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			GetMesh()->SetAnimInstanceClass(AnimClass);
		}

		if (PlaceholderBody) { PlaceholderBody->SetVisibility(false, true); }
		if (PlaceholderHead) { PlaceholderHead->SetVisibility(false, true); }
	}

	if (UStaticMesh* Weapon = Config->WeaponMesh.LoadSynchronous())
	{
		if (WeaponMesh)
		{
			WeaponMesh->SetStaticMesh(Weapon);
		}
	}
}

void AKnightCharacter::AttachWeapon()
{
	if (!WeaponMesh || !Config)
	{
		return;
	}

	if (GetMesh() && GetMesh()->GetSkeletalMeshAsset()
		&& GetMesh()->DoesSocketExist(Config->WeaponSocketName))
	{
		WeaponMesh->AttachToComponent(GetMesh(),
			FAttachmentTransformRules::SnapToTargetNotIncludingScale, Config->WeaponSocketName);
		WeaponMesh->SetRelativeScale3D(FVector(0.07f, 0.07f, 1.0f));
		WeaponMesh->SetRelativeLocation(FVector::ZeroVector);
		WeaponMesh->SetRelativeRotation(FRotator(0.f, 0.f, 0.f));
	}
	else if (PlaceholderBody)
	{
		// No skeleton yet: keep the grey box sword in the grey box hand.
		WeaponMesh->AttachToComponent(PlaceholderBody,
			FAttachmentTransformRules::KeepRelativeTransform);
	}
}

void AKnightCharacter::SetUpPlayerOrAI()
{
	if (IsDead())
	{
		return;
	}

	if (Config && Config->Team == EKnightTeam::Enemy && GetController() == nullptr)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		AKnightAIController* AI = GetWorld()->SpawnActor<AKnightAIController>(
			AKnightAIController::StaticClass(), GetActorLocation(), GetActorRotation(), Params);
		if (AI)
		{
			AI->Possess(this);
		}
	}
}

void AKnightCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	if (!PlayerInputComponent)
	{
		return;
	}

	// Legacy mappings on purpose: they live in Config/DefaultInput.ini, which means the
	// builder never has to create InputAction / IMC assets to get a playable build.
	PlayerInputComponent->BindAxis(TEXT("MoveForward"), this, &AKnightCharacter::Input_MoveForward);
	PlayerInputComponent->BindAxis(TEXT("MoveRight"), this, &AKnightCharacter::Input_MoveRight);
	PlayerInputComponent->BindAxis(TEXT("Turn"), this, &APawn::AddControllerYawInput);
	PlayerInputComponent->BindAxis(TEXT("LookUp"), this, &APawn::AddControllerPitchInput);

	PlayerInputComponent->BindAction(TEXT("Attack"), IE_Pressed, this, &AKnightCharacter::Input_AttackPressed);
	PlayerInputComponent->BindAction(TEXT("Jump"), IE_Pressed, this, &AKnightCharacter::Input_JumpPressed);
}

void AKnightCharacter::Input_MoveForward(float Value)
{
	if (Value == 0.f || IsDead() || !Controller)
	{
		return;
	}
	const FRotator YawOnly(0.f, Controller->GetControlRotation().Yaw, 0.f);
	AddMovementInput(FRotationMatrix(YawOnly).GetUnitAxis(EAxis::X), Value);
}

void AKnightCharacter::Input_MoveRight(float Value)
{
	if (Value == 0.f || IsDead() || !Controller)
	{
		return;
	}
	const FRotator YawOnly(0.f, Controller->GetControlRotation().Yaw, 0.f);
	AddMovementInput(FRotationMatrix(YawOnly).GetUnitAxis(EAxis::Y), Value);
}

void AKnightCharacter::Input_AttackPressed()
{
	RequestAttack();
}

void AKnightCharacter::Input_JumpPressed()
{
	if (!IsDead())
	{
		Jump();
	}
}

void AKnightCharacter::RequestAttack()
{
	if (Combat && !IsDead())
	{
		Combat->RequestAttack();
	}
}

EKnightTeam AKnightCharacter::GetTeam() const
{
	return Config ? Config->Team : EKnightTeam::Enemy;
}

bool AKnightCharacter::IsDead() const
{
	return Health ? Health->IsDead() : false;
}

float AKnightCharacter::GetIncomingDamageMultiplier() const
{
	return Config ? FMath::Max(0.f, Config->IncomingDamageMultiplier) : 1.f;
}

bool AKnightCharacter::CanBeHitBy(AActor* Attacker) const
{
	// Extension point: return false while dodging / in i-frames.
	return !IsDead();
}

void AKnightCharacter::OnKilled(AActor* Killer)
{
	UE_LOG(LogTemp, Warning, TEXT("[Knight] %s was killed by %s"), *GetName(), *GetNameSafe(Killer));

	if (Combat)
	{
		Combat->StopCombat();
	}

	// Ragdoll if we actually have a body to ragdoll.
	// (No bBlendPhysics: that member has moved behind accessors in recent engine versions.)
	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		if (SkelMesh->GetSkeletalMeshAsset())
		{
			SkelMesh->SetCollisionProfileName(TEXT("Ragdoll"));
			SkelMesh->SetAllBodiesSimulatePhysics(true);
			SkelMesh->WakeAllRigidBodies();
		}
		else
		{
			SkelMesh->SetVisibility(false, true);
			if (PlaceholderBody) { PlaceholderBody->SetVisibility(false, true); }
			if (PlaceholderHead) { PlaceholderHead->SetVisibility(false, true); }
		}
	}

	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	if (Config && Config->Team == EKnightTeam::Enemy)
	{
		// Trash mobs clean themselves up; the boss leaves a longer corpse.
		SetLifeSpan(Config->bIsBoss ? 30.f : 8.f);
	}
	else if (AController* Ctl = GetController())
	{
		DisableInput(nullptr);
	}
}
