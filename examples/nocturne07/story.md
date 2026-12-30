---
title: 雨夜第七号
subtitle: "NOCTURNE 07 — An Interactive Neo-Noir Film Built with Cutscene"
start: opening
resolution: 1280x720
fps: 24
vars:
  trust: 0
  has_key: false
  exposure: 0
---

## opening 午夜来电
video: clips/opening.mp4
午夜一点，暴雨冲刷旧城区。失踪三年的林晚打来了求救电话。
prompt: 无人机还有十秒抵达天台，你的决定？
prompt_at: -5.2
countdown: 5.0
default: bookshop
- 接应林晚，潜入旧书店暗室 -> bookshop [set: trust += 1, default]
- 冲出天台拦截无人机引开追兵 -> alley_ambush [set: exposure += 1; has_key = true]
- 匿名上报坐标，换取平安脱身 -> ending_informant

## bookshop 旧书店暗室
video: clips/bookshop.mp4
暖黄台灯下，林晚交出了被抹除的全城记忆备份，门外脚步声骤停。
prompt: 脚步声就停在门外，怎么办？
prompt_at: -5.0
countdown: 5.0
default: subway_tunnel
- 信任她，收下密钥走密道撤离 -> subway_tunnel [set: has_key = true; trust += 1, default]
- 扣下密钥，逼问她隐瞒的真相 -> interrogation [set: exposure += 1]

## alley_ambush 霓虹暗巷
video: clips/alley_ambush.mp4
你用电磁脉冲打穿了侦察机，从冒烟的残骸里夺下了最高权限密钥。
on_enter: exposure += 1
next: subway_tunnel

## interrogation 雨幕对峙
video: clips/interrogation.mp4
高架桥下暴雨如注。林晚说出了最残酷的真相：当年抹除你记忆的，正是你自己。
prompt: 警笛已经合围，你选择？
prompt_at: -5.0
countdown: 5.0
default: vault_gate
- 替她断后，把生路留给她 -> vault_gate [set: trust += 2; has_key = true, default]
- 夺过密钥，独自闯入记忆中枢 -> vault_gate [set: trust -= 2; has_key = true; exposure += 1]

## subway_tunnel 废弃地铁站
video: clips/subway_tunnel.mp4
积水的地下站台尽头，红色激光安检闸锁死了通往中枢的隧道。
prompt: 红色扫描闸挡住了去路
prompt_at: -5.0
countdown: 5.0
default: vault_gate
- 启用林晚的旧通道暗号悄然绕过 -> vault_gate [when: trust >= 1, set: trust += 1, default]
- 强行超载安检闸破门突入 -> vault_gate [set: exposure += 2]

## vault_gate 第七号记忆中枢
video: clips/vault_gate.mp4
地下大殿里千万道记忆光流悬在半空。这是天亮前最后一次写入机会。
prompt: 手已悬在第七号写入槽上，最终抉择？
prompt_at: -6.0
countdown: 6.0
default: ending_exile
- 【隐藏】广播全城记忆，彻底抹除追踪 -> ending_dawn [when: has_key == true and trust >= 2 and exposure <= 1]
- 超载主服务器，与系统同归于尽 -> ending_martyr [when: has_key == true]
- 销毁密钥，趁雨夜消失在雾里 -> ending_exile [default]

## ending_dawn 破晓协议
video: clips/ending_dawn.mp4
天亮了。金色晨光穿透雨云，整座城市终于记起了被删去的真相。
ending: true
ending_title: 真结局 · 破晓协议

## ending_martyr 霓虹余烬
video: clips/ending_martyr.mp4
记忆中枢化作漫天光雨冲破夜空。真相传遍了街头，而你留在了黎明之前。
ending: true
ending_title: 烈火结局 · 霓虹余烬

## ending_exile 雾中行者
video: clips/ending_exile.mp4
午夜轮渡驶入浓雾。有些真相，也许本来就该沉入海底。
ending: true
ending_title: 宿命结局 · 雾中行者

## ending_informant 暗线告密者
video: clips/ending_informant.mp4
账户多了一串冰冷数字，那个旧号码再也没有响过。今晚的雨，真安静。
ending: true
ending_title: 暗黑结局 · 暗线告密者
