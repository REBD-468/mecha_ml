// 对战规则（纯 C#，不依赖 Unity）。固定 60 次/秒推进，同样的种子和按键得到同样的结果。
using System;

namespace MechaDemo
{
    public enum Phase { Idle, Windup, Recover, Hitstun }
    public enum Attack { None, Light, Heavy, Special }

    /// <summary>按键下标，与线协议 keys[10] 一致：0-5 = Fire1-6，6 上，7 下，8 左，9 右。</summary>
    public static class Keys
    {
        public const int Count = 10;
        public const int Light = 0, Heavy = 1, Guard = 2, Special = 3;   // Fire5 / Fire6 本 demo 未使用
        public const int Up = 6, Down = 7, Left = 8, Right = 9;          // 上 / 下 本 demo 未使用
        public static int[] None() { return new int[Count]; }
    }

    public struct AttackSpec
    {
        public float Range, Damage, GaugeGain;
        public int Windup, Recover;

        public static AttackSpec Of(Attack a)
        {
            switch (a)
            {
                case Attack.Light: return new AttackSpec { Range = 1.8f, Damage = 6, GaugeGain = 10, Windup = 8, Recover = 14 };
                case Attack.Heavy: return new AttackSpec { Range = 2.4f, Damage = 16, GaugeGain = 15, Windup = 30, Recover = 26 };
                case Attack.Special: return new AttackSpec { Range = 4.0f, Damage = 30, GaugeGain = 0, Windup = 16, Recover = 30 };
                default: return new AttackSpec();
            }
        }
    }

    public sealed class Fighter
    {
        public const float MaxHp = 100f, MaxGauge = 100f;
        public float X, Hp, Gauge;
        public int Facing;              // +1 朝右，-1 朝左
        public Phase Phase;
        public Attack Attack;
        public int Timer;               // 当前阶段剩余 tick
        public bool Guarding;

        public Fighter(float x, int facing) { X = x; Facing = facing; Hp = MaxHp; }
        public bool IsWindingUp { get { return Phase == Phase.Windup; } }
    }

    public sealed class BattleSim
    {
        public const int TicksPerSecond = 60;
        public const int MaxTicks = 30 * TicksPerSecond;
        public const float HalfArena = 5f, MinGap = 1f;
        const float ForwardSpeed = 3.0f / TicksPerSecond, BackSpeed = 2.0f / TicksPerSecond;
        const int HitstunTicks = 12;
        const float GuardFactor = 0.2f;

        readonly Rng _rng;
        public Fighter A, B;            // A = 玩家 / 策略（左），B = 规则敌人（右）
        public int Tick, Round;
        public bool Done;

        public BattleSim(int seed) { _rng = new Rng(seed); Reset(); }

        public float Dist { get { return B.X - A.X; } }
        public bool Ko { get { return A.Hp <= 0 || B.Hp <= 0; } }
        /// <summary>A 获胜：回合结束时血量更高（同时归零或平血算没赢）。</summary>
        public bool Win { get { return Done && A.Hp > B.Hp; } }

        public void Reset()
        {
            A = new Fighter(-3f + _rng.Range(-1f, 1f), +1);
            B = new Fighter(+3f + _rng.Range(-1f, 1f), -1);
            Tick = 0; Done = false; Round++;
        }

        /// <summary>推进一个 tick。双方先行动，再同时结算命中，先后手公平。</summary>
        public void Step(int[] keysA, int[] keysB)
        {
            if (Done) return;
            Tick++;
            bool hitA = Act(A, keysA), hitB = Act(B, keysB);
            Move(A, keysA);
            Move(B, keysB);
            Attack atkA = A.Attack, atkB = B.Attack;
            if (hitA) Hit(A, B, atkA);
            if (hitB) Hit(B, A, atkB);
            Done = Ko || Tick >= MaxTicks;
        }

        // 返回 true 表示攻击在本 tick 打出
        static bool Act(Fighter f, int[] k)
        {
            f.Guarding = false;
            if (f.Phase != Phase.Idle && --f.Timer <= 0)
            {
                if (f.Phase == Phase.Windup)
                {
                    f.Phase = Phase.Recover;
                    f.Timer = AttackSpec.Of(f.Attack).Recover;
                    return true;
                }
                f.Phase = Phase.Idle;
                f.Attack = Attack.None;
            }
            if (f.Phase != Phase.Idle) return false;

            // 同时按下多个键时的优先级：防御 > 必杀 > 重击 > 轻击
            if (k[Keys.Guard] != 0) { f.Guarding = true; return false; }
            Attack a = Attack.None;
            if (k[Keys.Special] != 0 && f.Gauge >= Fighter.MaxGauge) { a = Attack.Special; f.Gauge = 0; }
            else if (k[Keys.Heavy] != 0) a = Attack.Heavy;
            else if (k[Keys.Light] != 0) a = Attack.Light;
            if (a != Attack.None)
            {
                f.Phase = Phase.Windup;
                f.Attack = a;
                f.Timer = AttackSpec.Of(a).Windup;
            }
            return false;
        }

        void Move(Fighter f, int[] k)
        {
            if (f.Phase != Phase.Idle || f.Guarding) return;
            int dir = k[Keys.Right] - k[Keys.Left];
            if (dir == 0) return;
            f.X += dir * (dir == f.Facing ? ForwardSpeed : BackSpeed);
            // 不能出界，也不能穿过对方
            if (f == A) f.X = Math.Max(-HalfArena, Math.Min(f.X, B.X - MinGap));
            else f.X = Math.Min(HalfArena, Math.Max(f.X, A.X + MinGap));
        }

        void Hit(Fighter from, Fighter to, Attack attack)
        {
            AttackSpec spec = AttackSpec.Of(attack);
            if (Dist > spec.Range) return;
            float dmg = to.Guarding ? spec.Damage * GuardFactor : spec.Damage;
            to.Hp = Math.Max(0, to.Hp - dmg);
            from.Gauge = Math.Min(Fighter.MaxGauge, from.Gauge + spec.GaugeGain);
            to.Gauge = Math.Min(Fighter.MaxGauge, to.Gauge + 5);
            if (!to.Guarding)               // 没防住：动作被打断
            {
                to.Phase = Phase.Hitstun;
                to.Attack = Attack.None;
                to.Timer = HitstunTicks;
            }
        }
    }

    /// <summary>自带随机数，避免不同 .NET 运行时的 System.Random 结果不同。</summary>
    public sealed class Rng
    {
        uint _s;
        public Rng(int seed) { _s = (uint)seed * 2654435761u + 0x9E3779B9u; if (_s == 0) _s = 1; }
        public float Next()
        {
            _s ^= _s << 13; _s ^= _s >> 17; _s ^= _s << 5;
            return (_s >> 8) / 16777216f;
        }
        public float Range(float a, float b) { return a + (b - a) * Next(); }
    }
}
