// Primary game module. All gameplay lives in the KnightCore plugin so the
// combat core stays reusable and this file never needs to change.
#include "Modules/ModuleManager.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, KnightGame, "KnightGame");
