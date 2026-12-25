// 两个规则 AI：敌人（有随机性）和示范者（行为克隆的学习目标）。
namespace MechaDemo
{
    /// <summary>敌人 B：靠近后随机出招，偶尔防御。每次决策保持若干 tick。</summary>
    public sealed class EnemyBrain
    {
        readonly Rng _rng;
        public EnemyBrain(int seed) { _rng = new Rng(seed + 7919); }

        public int[] Decide(BattleSim s)
        {
            int[] k = Keys.None();
            float r = _rng.Next();
            if (s.Dist > 2.2f)
            {
                if (s.B.Gauge >= Fighter.MaxGauge && s.Dist < 3.8f && r < 0.3f) k[Keys.Special] = 1;
                else if (r < 0.75f) k[Keys.Left] = 1;       // B 在右边，向左是靠近
                return k;
            }
            if (s.A.IsWindingUp && r < 0.25f) k[Keys.Guard] = 1;
            else if (r < 0.35f) k[Keys.Heavy] = 1;
            else if (r < 0.60f) k[Keys.Light] = 1;
            else if (r < 0.70f) k[Keys.Right] = 1;
            else if (s.Dist > 1.6f) k[Keys.Left] = 1;
            return k;
        }
    }

    /// <summary>
    /// 示范者 A：没有真人时提供 teleop。只根据 ML 端也看得到的观测做决定，
    /// 所以策略理论上能完全学会。
    /// </summary>
    public static class TeacherBrain
    {
        public static int[] Decide(BattleSim s)
        {
            int[] k = Keys.None();
            if (s.B.IsWindingUp && s.Dist <= 4.0f) k[Keys.Guard] = 1;
            else if (s.A.Gauge >= Fighter.MaxGauge && s.Dist <= 3.5f) k[Keys.Special] = 1;
            else if (s.Dist > 1.7f) k[Keys.Right] = 1;
            else k[Keys.Light] = 1;
            return k;
        }
    }
}
