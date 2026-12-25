// 线协议的游戏侧（同步请求/应答），见 docs/CSHARP_BRIDGE_PROTOCOL.md。纯 C#，不依赖 Unity。
//
// 时序：收到 action 后先把游戏推进 TicksPerAction 个 tick，**再**回 state，
// 这样 ML 端拿到的 next_obs / 伤害就是这个动作造成的结果。
using System;
using System.Globalization;
using System.Text;

namespace MechaDemo
{
    /// <summary>下行帧。字段名即 JSON 键名。</summary>
    [Serializable]
    public class BridgeRequest
    {
        public string type;
        public string cmd;
        public string control_mode;
        public int seq;
        public int[] keys;
    }

    public sealed class BridgeSession
    {
        public const string Protocol = "1.0";
        public const int TicksPerAction = 6;        // 每秒 10 次决策

        public readonly BattleSim Sim;
        readonly EnemyBrain _enemy;
        readonly Func<int[]> _teleop;

        int[] _keysA = Keys.None(), _keysB = Keys.None();
        int _ticksLeft, _seq;
        float _hpA, _hpB;

        /// <param name="teleop">真人按键来源；返回 null 时用规则示范者。</param>
        public BridgeSession(int seed, Func<int[]> teleop = null)
        {
            Sim = new BattleSim(seed);
            _enemy = new EnemyBrain(seed);
            _teleop = teleop;
        }

        /// <summary>有动作正在执行，需要继续调用 Tick()。</summary>
        public bool Pending { get { return _ticksLeft > 0; } }

        /// <summary>处理一帧请求。返回要立刻回复的 JSON；null 表示不用回复，或等动作执行完再回。</summary>
        public string Handle(BridgeRequest m)
        {
            if (m == null) return null;
            if (m.type == "hello") return Hello();
            if (m.type == "control" && m.cmd == "reset")
            {
                Sim.Reset();
                _ticksLeft = 0;
                _seq = 0;
                BeginStep(Keys.None());
                _ticksLeft = 0;
                return State();
            }
            // control:set_mode 不应答；本 demo 尚未实现三档控制权切换
            if (m.type == "action" && m.keys != null && m.keys.Length == Keys.Count)
            {
                _seq = m.seq;
                BeginStep(m.keys);
                if (!Sim.Done) return null;
                _ticksLeft = 0;                     // 回合已结束：原样再回一次终局状态
                return State();
            }
            return null;
        }

        /// <summary>推进一个 tick；动作执行完时返回 state，否则返回 null。</summary>
        public string Tick()
        {
            if (_ticksLeft <= 0) return null;
            Sim.Step(_keysA, _keysB);
            _ticksLeft = Sim.Done ? 0 : _ticksLeft - 1;
            return _ticksLeft == 0 ? State() : null;
        }

        /// <summary>设定双方接下来的动作。ML 控制和本地试玩共用。</summary>
        public void BeginStep(int[] keysA)
        {
            _keysA = keysA;
            _keysB = _enemy.Decide(Sim);
            _ticksLeft = TicksPerAction;
            _hpA = Sim.A.Hp;
            _hpB = Sim.B.Hp;
        }

        string State()
        {
            float dealt = _hpB - Sim.B.Hp, taken = _hpA - Sim.A.Hp;
            float reward = dealt - taken + (Sim.Win ? 50f : 0f);
            int[] teleop = (_teleop != null ? _teleop() : null) ?? TeacherBrain.Decide(Sim);
            var sb = new StringBuilder(512);
            sb.Append("{\"type\":\"state\",\"seq\":").Append(_seq)
              .Append(",\"tick\":").Append(Sim.Tick)
              .Append(",\"observation\":{\"dist\":[").Append(F(Sim.Dist))
              .Append("],\"hp_self\":[").Append(F(Sim.A.Hp))
              .Append("],\"hp_enemy\":[").Append(F(Sim.B.Hp))
              .Append("],\"gauge\":[").Append(F(Sim.A.Gauge))
              .Append("],\"enemy_windup\":[").Append(Sim.B.IsWindingUp ? "1.0" : "0.0")
              .Append("]},\"reward\":").Append(F(reward))
              .Append(",\"done\":").Append(B(Sim.Done))
              .Append(",\"info\":{\"win\":").Append(B(Sim.Win))
              .Append(",\"ko\":").Append(B(Sim.Ko))
              .Append(",\"damage_dealt\":").Append(F(dealt))
              .Append(",\"damage_taken\":").Append(F(taken))
              .Append(",\"intervened\":false,\"round\":").Append(Sim.Round)
              .Append("},\"teleop\":[").Append(string.Join(",", teleop)).Append("]}");
            return sb.ToString();
        }

        static string Hello()
        {
            return "{\"type\":\"hello\",\"protocol\":\"" + Protocol + "\",\"obs_spec\":{\"type\":\"dict\",\"spaces\":{"
                + Box("dist", 2 * BattleSim.HalfArena) + "," + Box("hp_self", Fighter.MaxHp) + ","
                + Box("hp_enemy", Fighter.MaxHp) + "," + Box("gauge", Fighter.MaxGauge) + ","
                + Box("enemy_windup", 1f)
                + "}},\"act_spec\":{\"type\":\"multibinary\",\"n\":" + Keys.Count + "},"
                + "\"scene\":{\"scene_id\":\"unity_demo\",\"convention\":\"unity_lh_yup\",\"unit_scale\":1.0,"
                + "\"frames\":{},\"arena_bounds\":{\"min\":[-5,0,-1],\"max\":[5,3,1]},\"ext\":{}}}";
        }

        static string Box(string name, float high)
        {
            return "\"" + name + "\":{\"type\":\"box\",\"dim\":1,\"low\":[0.0],\"high\":[" + F(high) + "]}";
        }

        static string F(float v) { return v.ToString("0.0###", CultureInfo.InvariantCulture); }
        static string B(bool v) { return v ? "true" : "false"; }
    }
}
