#pragma once

namespace RaidConfig
{
    constexpr float MapWidth = 500.0f;
    constexpr float MapLength = 720.0f;
    constexpr float RaidDuration = 1500.0f;
    constexpr float DayNightCycleSeconds = 1440.0f;
    constexpr float RaidStartHour = 15.0f;
    constexpr int MinPlayers = 6, MaxPlayers = 8;
    constexpr int InitialAICount = 10, MaxActiveAI = 12, MaxTotalAISpawns = 20;
    constexpr int SpawnCandidateCount = 16;
    constexpr float PreferredSpawnSeparation = 120.0f;
    constexpr int ExtractionCount = 4;
    constexpr float DefaultExtractTime = 8.0f;
    constexpr int LootPointCount = 100;
    constexpr float WalkSpeed = 3.0f, RunSpeed = 6.0f;
    // Map 01 MVP uses the reduced counts specified in section 11.
    constexpr int MvpLootCount = 20;
    constexpr int EnemyMinCount = 10, EnemyMaxCount = 10;
    constexpr float EnemySpawnRadius = 12.0f, EnemySpawnPlayerSeparation = 45.0f;
    constexpr float EnemyDetectionRange = 40.0f, EnemyAttackRange = 22.0f;
    constexpr float EnemyPressureRange = 6.0f, EnemyGunshotHearingRange = 65.0f;
    constexpr float EnemySuppressionSeconds = 2.5f, EnemyCoverSearchRadius = 10.0f;
    constexpr float EnemyCoverRecheckSeconds = 1.0f, EnemyCoverMoveSpeed = 3.6f;
    constexpr float EnemyCoverHideSeconds = 1.2f, EnemyCoverPeekSeconds = 1.0f;
    constexpr float EnemySearchSeconds = 12.0f, EnemyFireInterval = 0.85f;
    constexpr float EnemyPatrolSpeed = 1.8f, EnemyChaseSpeed = 4.2f;
    constexpr float EnemySearchSpeed = 3.4f, EnemyApproachSpeed = 2.6f;
    static_assert(EnemyMinCount > 0 && EnemyMinCount <= EnemyMaxCount && EnemyMaxCount <= MaxActiveAI,
        "Enemy spawn range must fit the active AI limit");
    constexpr float ExtractRadius = 6.0f;
}
