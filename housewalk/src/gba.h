#ifndef GBA_H
#define GBA_H
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#define REG_DISPCNT     (*(volatile u16 *)0x04000000)
#define REG_VCOUNT      (*(volatile u16 *)0x04000006)
#define REG_BG0CNT      (*(volatile u16 *)0x04000008)
#define REG_BG1CNT      (*(volatile u16 *)0x0400000A)
#define REG_BG0HOFS     (*(volatile u16 *)0x04000010)
#define REG_BG0VOFS     (*(volatile u16 *)0x04000012)
#define REG_BG1HOFS     (*(volatile u16 *)0x04000014)
#define REG_BG1VOFS     (*(volatile u16 *)0x04000016)
#define REG_SOUND1CNT_L (*(volatile u16 *)0x04000060)
#define REG_SOUND1CNT_H (*(volatile u16 *)0x04000062)
#define REG_SOUND1CNT_X (*(volatile u16 *)0x04000064)
#define REG_SOUNDCNT_L  (*(volatile u16 *)0x04000080)
#define REG_SOUNDCNT_H  (*(volatile u16 *)0x04000082)
#define REG_SOUNDCNT_X  (*(volatile u16 *)0x04000084)
#define REG_KEYINPUT    (*(volatile u16 *)0x04000130)

#define PAL_BG   ((volatile u16 *)0x05000000)
#define PAL_OBJ  ((volatile u16 *)0x05000200)
#define VRAM16   ((volatile u16 *)0x06000000)
#define VRAM32   ((volatile u32 *)0x06000000)
#define OBJ_VRAM ((volatile u32 *)0x06010000)
#define OAM      ((volatile u16 *)0x07000000)

#define KEY_A      0x0001
#define KEY_B      0x0002
#define KEY_SELECT 0x0004
#define KEY_START  0x0008
#define KEY_RIGHT  0x0010
#define KEY_LEFT   0x0020
#define KEY_UP     0x0040
#define KEY_DOWN   0x0080
#endif
