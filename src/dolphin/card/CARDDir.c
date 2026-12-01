#include <SDKVersion.h>
#include <dolphin/card.h>
#include <dolphin/dsp.h>
#include <dolphin/dvd.h>
#include <dolphin/os.h>

#include <dolphin/CARDPriv.h>

CARDDir* __CARDGetDirBlock(CARDControl* card) {
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 54 // ASSERT below must report line 54 (debug builds); recompute on edit
  ASSERT(card->currentDir);
#endif
  return card->currentDir;
}

static void WriteCallback(s32 chan, s32 result) {
  CARDControl* card;
  CARDCallback callback;
  CARDDir* dir0;
  CARDDir* dir1;

  card = &__CARDBlock[chan];
  if (0 <= result) {
    dir0 = (CARDDir*)((u8*)card->workArea + CARD_SYSTEM_BLOCK_SIZE);
    dir1 = (CARDDir*)((u8*)card->workArea + 2 * CARD_SYSTEM_BLOCK_SIZE);
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 85 // ASSERT below must report line 85 (debug builds); recompute on edit
    ASSERT(card->currentDir);
#endif

    if (card->currentDir == dir0) {
      card->currentDir = dir1;
      memcpy(dir1, dir0, CARD_SYSTEM_BLOCK_SIZE);
    } else {
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 94 // ASSERT below must report line 94 (debug builds); recompute on edit
      ASSERT(card->currentDir == dir1);
#endif
      card->currentDir = dir0;
      memcpy(dir0, dir1, CARD_SYSTEM_BLOCK_SIZE);
    }
  }

error:
  if (card->apiCallback == NULL) {
    __CARDPutControlBlock(card, result);
  }
  callback = card->eraseCallback;
  if (callback) {
    card->eraseCallback = NULL;
    callback(chan, result);
  }
}

static void EraseCallback(s32 chan, s32 result) {
  CARDControl* card;
  CARDCallback callback;
  CARDDir* dir;
#if SDK_VERSION <= SDK_VERSION_DOLPHIN_2003_02
  u32 tmp[2];
#endif
  u32 addr;

  card = &__CARDBlock[chan];
  if (result < 0) {
    goto error;
  }

  dir = __CARDGetDirBlock(card);
  addr = ((u32)dir - (u32)card->workArea) / CARD_SYSTEM_BLOCK_SIZE * card->sectorSize;
  result = __CARDWrite(chan, addr, CARD_SYSTEM_BLOCK_SIZE, dir, WriteCallback);
  if (result < 0) {
    goto error;
  }

  return;

error:
  if (card->apiCallback == NULL) {
    __CARDPutControlBlock(card, result);
  }
  callback = card->eraseCallback;
  if (callback) {
    card->eraseCallback = NULL;
    callback(chan, result);
  }
}

#line 167
s32 __CARDUpdateDir(s32 chan, CARDCallback callback) {
  CARDControl* card;
  CARDDirCheck* check;
#if SDK_VERSION <= SDK_VERSION_DOLPHIN_2003_02
  u32 tmp[2];
#endif
  u32 addr;
  CARDDir* dir;

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
  ASSERT(0 <= chan && chan < 2);
#endif
  card = &__CARDBlock[chan];
  if (!card->attached) {
    return CARD_RESULT_NOCARD;
  }

  dir = __CARDGetDirBlock(card);
  check = __CARDGetDirCheck(dir);
  ++check->checkCode;
  __CARDCheckSum(dir, CARD_SYSTEM_BLOCK_SIZE - sizeof(u32), &check->checkSum, &check->checkSumInv);
  DCStoreRange(dir, CARD_SYSTEM_BLOCK_SIZE);

  card->eraseCallback = callback;
  addr = ((u32)dir - (u32)card->workArea) / CARD_SYSTEM_BLOCK_SIZE * card->sectorSize;
  return __CARDEraseSector(chan, addr, EraseCallback);
}
