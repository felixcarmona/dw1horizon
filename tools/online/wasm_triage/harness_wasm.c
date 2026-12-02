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
extern void BTL_renderEFEEngine(void);
void hw_gte_init(void)
{
	SetGeomScreen(VIEWPORT_DISTANCE);
	SetGeomOffset(160 - DRAWING_OFFSET_X, 120 - DRAWING_OFFSET_Y); /* the centre isOffScreen measures from */
}

/* what the battle's modPresent does that the fight depends on: the render pass is where HP and MP are applied
 * (hpDamageBuffer, mpDamageBuffer drain in the HUD bars): run those two renderers for their effect on the fight; the
 * picture they build goes to the discarded packet area */
/* PSDCNT: libgs.h (libgte_c.c) */
static void hw_render_logic(void)
{
	/* a new frame, as the game's GsSwapDispBuff: PSDCNT is never 0, or a dirty bone (flg 0) would read as cached
	   this frame and keep a stale world matrix (the hit reactions face the attack from those matrices) */
	if (++PSDCNT == 0) PSDCNT = 1;
	BTL_renderPartnerStatusBars(0);
	BTL_renderEnemyHPBars();
	{ /* the model renderer rebuilds every bone's world matrix (GsGetLws); the effect hit boxes and the hit tests read them */
		int32_t k;
		for (k = 0; k <= ENEMY_COUNT; k++) {
			Entity *en = ENTITY_TABLE[COMBAT_DATA_PTR->player.entityIds[k]];
			PositionData *pd = en->posData;
			int32_t b, nb = DIGI_PARA(en->type).boneCount;
			MATRIX lw, ls;
			for (b = 0; b < nb; b++) pd[b].posMatrix.flg = 0; /* as modFlagBones */
			for (b = 0; b < nb; b++, pd++) {
				if (pd->obj.tmd != NULL) {
					GsGetLws(pd->obj.coord2, &lw, &ls);
				}
			}
		}
	}
	GsSetLsMatrix(&GsWSMATRIX); /* the camera the renderers project with */
	BTL_renderEFEEngine(); /* the effect scripts' second half: positions, hit boxes, their particles */
}

void hw_post(void)
{
	hw_render_logic();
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
extern int32_t BTL_onlineRefHooked(void);
extern int BTL_onlineRefRand(void);
int rand(void)
{
	hw_trace_rand();
	if (BTL_onlineRefHooked()) return BTL_onlineRefRand(); /* the online fight: the session's streams */
	volatile uint32_t *seed = (volatile uint32_t *)0x80008464;
	*seed = *seed * 0x41C64E6Du + 0x3039u;
	return (int)((*seed >> 16) & 0x7fff);
}

/* particle sprites are drawing only (they project through the GTE and draw a quad); the effect engine's render keeps
   the scripts and the hit boxes, which are the fight */
void __wrap_renderFXParticle(void *pos, int32_t size, void *color) { (void)pos; (void)size; (void)color; }

/* debug: log calls of a function through the linker's --wrap (set LOG2=1 in run_tick.mjs) */
__attribute__((import_module("env"), import_name("hw_log2"))) void hw_log2(int32_t a, int32_t b, int32_t c);
extern void __real_BTL_stopEFESubEffect(int32_t a, int32_t b);
void __wrap_BTL_stopEFESubEffect(int32_t a, int32_t b) { __real_BTL_stopEFESubEffect(a, b); hw_log2(a, b, EFE_SCRIPT_CONTEXT ? (int32_t)EFE_SCRIPT_CONTEXT->instance : -7); }

extern void __real_BTL_removeMoveEffect(DigimonEntity *d, FighterData *f);
void __wrap_BTL_removeMoveEffect(DigimonEntity *d, FighterData *f) { hw_log2((int32_t)d, d->stats.current.efeSubEffect, f->activeEffectSlot); __real_BTL_removeMoveEffect(d, f); }

/* ---- the online fight (the referee, server/online/referee): one tick of BTL_battleMain's online loop with the
 * battle overlay's own code (battle_main.c, BTL_onlineRef*). modPresent is linked through --wrap: the drawing is not
 * run, the part of it the fight depends on is (hw_render_logic). 1: the tick ran; 0: the fight was already over. */
extern int32_t BTL_onlineRefBefore(uint32_t pad0, uint32_t pad1);
extern void BTL_onlineRefAfter(void);
extern int32_t BTL_onlineRefArea(Entity *entity, VECTOR *from, int32_t w, int32_t h);
extern void BTL_battleTickFrame(void);
int32_t hw_ol_tick(uint32_t pad0, uint32_t pad1)
{
	if (!BTL_onlineRefBefore(pad0, pad1)) return 0;
	BTL_tickPartnerAI();
	BTL_tickEnemyAI();
	BTL_tickFighterStates();
	BTL_tickPartnerWaypointTrail();
	BTL_battleTickFrame();
	BTL_tickQuickStartText();
	BTL_onlineRefAfter();
	BATTLE_FRAME_COUNT++;
	return 1;
}

void __wrap_modPresent(int32_t mode, void *rollback)
{
	(void)mode;
	(void)rollback;
	hw_render_logic();
}

/* main's combat area (map.c's, renamed by bootstrap.sh) or, during an online fight, the match's box */
extern int32_t entityCheckCombatArea_psx(Entity *entity, VECTOR *target, int32_t w, int32_t h);
int32_t entityCheckCombatArea(Entity *entity, VECTOR *target, int32_t w, int32_t h)
{
	return BTL_onlineRefHooked() ? BTL_onlineRefArea(entity, target, w, h) : entityCheckCombatArea_psx(entity, target, w, h);
}
