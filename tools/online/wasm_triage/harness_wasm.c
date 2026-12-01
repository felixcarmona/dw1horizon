/* Harness entry points for running the battle logic in wasm from a PlayStation RAM snapshot (spike 0.1, step 3).
 * hw_tick is one iteration of BTL_battleMain's fight loop up to the point where the game calls modPresent (the point
 * battlecheck.py logs at); hw_post finishes the iteration of the snapshot's own tick (what follows modPresent). The
 * renderer pass inside modPresent is not run. */
#include <dw/mod_hard.h>
#include <inline_n.h>
#include <libetc.h>
#include <libgpu.h>
#include <libgte.h>
#include <dw/mod_battle.h>
#include <dw/mod_options.h>
#include <dw/caps.h> /* MOD (caps) */
#include <dw/attack_object.h>
#include <dw/btl.h>
#include <dw/combat.h>
#include <dw/tech_rules.h>
#include <dw/ids.h>
#include <dw/pstat.h> /* MOD (timed battle) */
#include <dw/script.h>
#include <dw/item.h>
#include <dw/math.h>
#include <dw/mod_present.h>
#include <dw/mod_qol.h>
#include <dw/move.h>
#include <dw/species.h>
#include <dw/params.h>
#include <dw/script.h>
#include <dw/sound.h>
#include <dw/sound_async.h>
#include <dw/swap.h>
#include <dw/version.h>
#include <dw/mod_rules.h>
#include "common.h"

void tickObjects(void);
void handlePause(void);
void BTL_tickPartnerAI(void); void BTL_tickEnemyAI(void); void BTL_tickFighterStates(void); void BTL_tickPartnerWaypointTrail(void); void BTL_tickQuickStartText(void); void BTL_modSpeedBeforeTick(void);
extern int32_t ACTIVE_FRAMEBUFFER;
extern GsOT GS_ORDERING_TABLE[];
extern PACKET GS_WORK_BASES[2][0x14000];
extern void BTL_tickPartnerAI(void);
extern void BTL_tickEnemyAI(void);
extern void BTL_tickFighterStates(void);
extern void BTL_tickPartnerWaypointTrail(void);
extern void BTL_tickQuickStartText(void);
extern int32_t BTL_isBattleFinished(void);

/* pad state read by PadRead(1); the harness sets it per tick */
uint32_t hw_pad;

/* the rest of the loop iteration after modPresent */
/* the GTE control registers are not in a RAM dump: the render code sets them (H and the offset), read from the emulator */
extern int32_t VIEWPORT_DISTANCE, DRAWING_OFFSET_X, DRAWING_OFFSET_Y;
extern void BTL_renderPartnerStatusBars(int16_t idx);
extern void BTL_renderEnemyHPBars(void);
void hw_gte_init(void)
{
	SetGeomScreen(VIEWPORT_DISTANCE);
	SetGeomOffset(160 - DRAWING_OFFSET_X, 120 - DRAWING_OFFSET_Y); /* the centre isOffScreen measures from */
}

void hw_post(void)
{
	/* the render pass is where HP and MP are applied (hpDamageBuffer, mpDamageBuffer drain in the HUD bars): run those two
	 * renderers for their effect on the fight; the picture they build goes to the discarded packet area */
	BTL_renderPartnerStatusBars(0);
	BTL_renderEnemyHPBars();
	POLLED_INPUT_PREVIOUS = POLLED_INPUT;
	BTL_tickQuickStartText();
	handlePause();
	BATTLE_FRAME_COUNT++;
}

/* one logic tick, up to (not including) modPresent */
void hw_tick(void)
{
	BTL_tickPartnerAI();
	BTL_tickEnemyAI();
	BTL_tickFighterStates();
	BTL_tickPartnerWaypointTrail();
	/* BTL_battleTickFrame without its modPresent */
	BTL_modSpeedBeforeTick();
	modTickStart(MOD_PRESENT_BATTLE);
	POLLED_INPUT = PadRead(1);
	modSpeedInput();
	ACTIVE_FRAMEBUFFER = GsGetActiveBuff();
	ACTIVE_ORDERING_TABLE = &GS_ORDERING_TABLE[ACTIVE_FRAMEBUFFER];
	GsSetWorkBase(GS_WORK_BASES[ACTIVE_FRAMEBUFFER]);
	GsClearOt(0, 0, ACTIVE_ORDERING_TABLE);
	tickObjects();
}

int32_t hw_finished(void) { return BTL_isBattleFinished(); }

/* the BIOS rand (A0:2F): the seed is the word at 0x8464 of the snapshot */
__attribute__((import_module("env"), import_name("hw_trace_rand"))) void hw_trace_rand(void);
int rand(void)
{
	hw_trace_rand();
	volatile uint32_t *seed = (volatile uint32_t *)0x80008464;
	*seed = *seed * 0x41C64E6Du + 0x3039u;
	return (int)((*seed >> 16) & 0x7fff);
}
