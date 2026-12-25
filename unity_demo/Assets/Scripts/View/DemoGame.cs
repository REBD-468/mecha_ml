// Demo 入口。按 Play 时自动创建，不需要搭场景、不需要往 Inspector 拖东西。
using System;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using UnityEngine;

namespace MechaDemo
{
    public sealed class DemoGame : MonoBehaviour
    {
        const int DefaultPort = 50101;              // 与 RemoteFightEnv 默认端口一致
        const float TickSeconds = 1f / BattleSim.TicksPerSecond;
        const int MaxTicksPerFrame = 8;             // 卡顿后不追帧太多
        const long TurboBudgetMs = 12;

        BridgeSession _session;
        UdpServer _server;
        IPEndPoint _client;                         // 等待回复的 ML 端
        string _serverError;
        readonly KeyboardPad _pad = new KeyboardPad();
        MechView _viewA, _viewB;

        bool _remote;                               // 由 ML 控制（收到 reset / action 后进入，按 R 退出）
        bool _turbo;                                // 不按实时播放，全速运行
        bool _humanTeleop;                          // 示范动作来自键盘（否则来自规则示范者）
        float _accumulator, _restartTimer;
        int _roundsPlayed, _roundsWon;
        bool _roundCounted;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot() { new GameObject("MechaDemo").AddComponent<DemoGame>(); }

        void Start()
        {
            Application.runInBackground = true;     // 切到终端跑 Python 时游戏不能暂停
            _session = new BridgeSession(0, () => _humanTeleop ? _pad.Sample() : null);
            int port = DefaultPort;
            string[] args = Environment.GetCommandLineArgs();
            for (int i = 0; i + 1 < args.Length; i++)
                if (args[i] == "-mechaPort") int.TryParse(args[i + 1], out port);
            try
            {
                _server = new UdpServer(port);
                UnityEngine.Debug.Log("[MechaDemo] 监听 UDP 127.0.0.1:" + port);
            }
            catch (SocketException e)
            {
                _serverError = "端口 " + port + " 打不开（可能已有一个 demo 在运行）：" + e.Message;
                UnityEngine.Debug.LogError("[MechaDemo] " + _serverError);
            }
            Stage.Build();
            _viewA = new MechView("Player", new Color(0.20f, 0.50f, 0.95f));
            _viewB = new MechView("Enemy", new Color(0.90f, 0.30f, 0.25f));
        }

        void OnDestroy() { if (_server != null) _server.Dispose(); }

        void Update()
        {
            _pad.Poll();
            if (_pad.Pressed(KeyCode.H)) _humanTeleop = !_humanTeleop;
            if (_pad.Pressed(KeyCode.T)) _turbo = !_turbo;
            if (_pad.Pressed(KeyCode.R)) { _remote = false; NewLocalRound(); }

            if (_turbo && _remote) RunTurbo();
            else
            {
                Receive(0);
                _accumulator = Mathf.Min(_accumulator + Time.deltaTime, MaxTicksPerFrame * TickSeconds);
                while (_accumulator >= TickSeconds)
                {
                    _accumulator -= TickSeconds;
                    if (_remote) TickRemote(); else TickLocal();
                }
            }
            _pad.EndFrame();
            _viewA.Sync(_session.Sim.A);
            _viewB.Sync(_session.Sim.B);
        }

        // ---------- ML 控制 ----------
        void RunTurbo()
        {
            Stopwatch sw = Stopwatch.StartNew();
            while (sw.ElapsedMilliseconds < TurboBudgetMs)
            {
                while (_session.Pending) TickRemote();
                Receive(1);
            }
        }

        // 执行完一个动作前不取下一包，保证一问一答
        void Receive(int waitMs)
        {
            Packet p;
            while (_server != null && !_session.Pending && _server.TryTake(out p, waitMs))
            {
                BridgeRequest m;
                try { m = JsonUtility.FromJson<BridgeRequest>(p.Json); }
                catch (ArgumentException) { continue; }
                if (m == null) continue;
                bool reset = m.type == "control" && m.cmd == "reset";
                if (reset || m.type == "action") { _remote = true; _client = p.From; }
                if (reset) _roundCounted = false;
                string reply = _session.Handle(m);
                if (reply != null) _server.Send(reply, p.From);
            }
        }

        void TickRemote()
        {
            string reply = _session.Tick();
            if (reply == null) return;
            CountRound();
            _server.Send(reply, _client);
        }

        // ---------- 本地试玩：键盘对规则敌人 ----------
        void TickLocal()
        {
            if (_session.Sim.Done)
            {
                CountRound();
                _restartTimer += TickSeconds;
                if (_restartTimer > 2f) NewLocalRound();
                return;
            }
            if (!_session.Pending) _session.BeginStep(_pad.Sample());
            _session.Tick();
        }

        void NewLocalRound()
        {
            _session.Handle(new BridgeRequest { type = "control", cmd = "reset" });
            _restartTimer = 0;
            _roundCounted = false;
        }

        void CountRound()
        {
            if (!_session.Sim.Done || _roundCounted) return;
            _roundCounted = true;
            _roundsPlayed++;
            if (_session.Sim.Win) _roundsWon++;
        }

        // ---------- 界面 ----------
        void OnGUI()
        {
            _pad.OnGuiEvent(Event.current);
            if (_session == null || Event.current.type != EventType.Repaint) return;
            float s = Screen.height / 720f;
            GUI.matrix = Matrix4x4.Scale(new Vector3(s, s, 1));
            float w = Screen.width / s;
            BattleSim sim = _session.Sim;
            Hud.Bar(new Rect(30, 24, 420, 26), sim.A.Hp / Fighter.MaxHp, new Color(0.25f, 0.75f, 0.35f), "我方 " + sim.A.Hp.ToString("0"));
            Hud.Bar(new Rect(w - 450, 24, 420, 26), sim.B.Hp / Fighter.MaxHp, new Color(0.85f, 0.35f, 0.25f), "敌方 " + sim.B.Hp.ToString("0"));
            Hud.Bar(new Rect(30, 56, 260, 14), sim.A.Gauge / Fighter.MaxGauge, new Color(0.95f, 0.75f, 0.20f), null);
            Hud.Bar(new Rect(w - 290, 56, 260, 14), sim.B.Gauge / Fighter.MaxGauge, new Color(0.95f, 0.75f, 0.20f), null);
            int left = Mathf.CeilToInt((BattleSim.MaxTicks - sim.Tick) / (float)BattleSim.TicksPerSecond);
            Hud.Text(new Rect(w / 2 - 60, 18, 120, 40), left.ToString(), 30, TextAnchor.MiddleCenter);
            if (sim.Done) Hud.Text(new Rect(w / 2 - 200, 200, 400, 70), sim.Win ? "胜利" : "没有获胜", 48, TextAnchor.MiddleCenter);

            string mode = _remote ? "ML 控制中" + (_turbo ? "（加速）" : "") : "本地试玩";
            string status = mode + "    示范来源：" + (_humanTeleop ? "键盘" : "规则示范者")
                + "    战绩：" + _roundsWon + " / " + _roundsPlayed;
            Hud.Text(new Rect(30, 632, w - 60, 28), _serverError ?? status, 18, TextAnchor.MiddleLeft);
            Hud.Text(new Rect(30, 662, w - 60, 28),
                "A/D 移动   J 轻击   K 重击   L 防御   I 必杀（能量满）   |   H 切换示范来源   T 加速   R 回到本地试玩",
                16, TextAnchor.MiddleLeft);
        }
    }
}
