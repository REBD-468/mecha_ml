// GameBridge.cs — Unity(C#) 侧桥接，环境 API 在游戏侧的落地。
//
// 把本脚本作为 MonoBehaviour 挂到场景中的一个空物体上。它开一个 UDP 端口，按
// docs/CSHARP_BRIDGE_PROTOCOL.md 的「同步请求/应答」模式与 ML 进程通信：
//   收到 hello   -> 回 obs_spec/act_spec/scene
//   收到 control:reset -> 重开一回合并回 state
//   收到 action  -> 写入 Neo_PlayerController.new_key_inputs[] 并回 state
//
// 两个逻辑角色：
//   [ArmInputBridge] 动作入：把 keys[10] 写进游戏输入数组（不改战斗逻辑）。
//   [StateExporter]  状态出：从 BattleSystem / Neo_CharaMoveMaster 读观测与 info。
//
// 注意：本文件依赖游戏类型（Neo_PlayerController / BattleSystem），需放入已包含
// 这些类型的 Unity 工程中编译。标有 TODO 的处按你的工程实际字段接线。
//
// 说明：Unity 的 UDP 收发放在后台线程，解析出的请求用一个队列交给主线程处理，
// 因为读写游戏对象只能在主线程（Update）中进行。

// 依赖：Newtonsoft.Json（游戏 References/ 已包含 Newtonsoft.Json.dll）。
using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;

public class GameBridge : MonoBehaviour
{
    [Header("网络")]
    public int listenPort = 50101;
    public const string Protocol = "1.0";

    [Header("游戏引用（在 Inspector 里拖进来）")]
    public contrl.Neo_PlayerController player1;   // 写 new_key_inputs[] 的目标
    public BattleSystem battle;                   // 读血量/回合/胜负

    private UdpClient _udp;
    private Thread _rxThread;
    private volatile bool _running;

    // 后台线程收到的请求，交由主线程处理
    private readonly Queue<(string json, IPEndPoint from)> _inbox = new Queue<(string, IPEndPoint)>();
    private readonly object _lock = new object();

    void Start()
    {
        _udp = new UdpClient(listenPort);
        _running = true;
        _rxThread = new Thread(RxLoop) { IsBackground = true };
        _rxThread.Start();
        Debug.Log($"[GameBridge] 监听 UDP {listenPort}");
    }

    void OnDestroy()
    {
        _running = false;
        try { _udp?.Close(); } catch { }
    }

    private void RxLoop()
    {
        var any = new IPEndPoint(IPAddress.Any, 0);
        while (_running)
        {
            try
            {
                byte[] data = _udp.Receive(ref any);
                string json = Encoding.UTF8.GetString(data);
                lock (_lock) { _inbox.Enqueue((json, new IPEndPoint(any.Address, any.Port))); }
            }
            catch (SocketException) { if (!_running) break; }
            catch (ObjectDisposedException) { break; }
        }
    }

    void Update()
    {
        // 在主线程处理所有积压请求（可安全读写游戏对象）
        while (true)
        {
            (string json, IPEndPoint from) item;
            lock (_lock)
            {
                if (_inbox.Count == 0) break;
                item = _inbox.Dequeue();
            }
            Handle(item.json, item.from);
        }
    }

    private void Handle(string json, IPEndPoint from)
    {
        JObject msg;
        try { msg = JObject.Parse(json); } catch { return; }
        string type = (string)msg["type"];

        if (type == "hello")
        {
            Send(HelloFrame(), from);
        }
        else if (type == "control")
        {
            string cmd = (string)msg["cmd"];
            if (cmd == "reset")
            {
                ResetRound();                 // TODO: 调你的回合重开逻辑
                Send(StateFrame(0.0, false, EmptyInfo()), from);
            }
            else if (cmd == "set_mode")
            {
                // TODO: 根据 control_mode 切换 shadow/autonomy/intervention（控制权三档）
                // fire-and-forget，不应答
            }
        }
        else if (type == "action")
        {
            var keys = msg["keys"]?.ToObject<List<int>>();
            ApplyKeys(keys);                   // [ArmInputBridge] 动作入
            StepOneFrame();                    // TODO: 若游戏非逐帧步进，可留空
            Send(StateFrame(ReadReward(), ReadDone(), ReadInfo()), from);
        }
    }

    // ================= [ArmInputBridge] 动作入 =================
    private void ApplyKeys(List<int> keys)
    {
        if (player1 == null || keys == null) return;
        // keys[0..5]=Fire1-6, 6=上,7=下,8=左,9=右（与 new_key_inputs 对齐）
        for (int i = 0; i < 10 && i < keys.Count; i++)
            player1.new_key_inputs[i] = keys[i];
        player1.control_OK = true;
    }

    // ================= [StateExporter] 状态出 =================
    private string StateFrame(double reward, bool done, Dictionary<string, object> info)
    {
        var sb = new StringBuilder();
        sb.Append("{\"type\":\"state\",\"observation\":");
        sb.Append(ObservationJson());               // TODO: 从 battle 读真实值
        sb.Append(",\"reward\":").Append(reward.ToString(System.Globalization.CultureInfo.InvariantCulture));
        sb.Append(",\"done\":").Append(done ? "true" : "false");
        sb.Append(",\"info\":").Append(JsonConvert.SerializeObject(info));
        sb.Append(",\"teleop\":").Append(TeleopJson());  // TODO: 读主臂遥操作动作
        sb.Append("}");
        return sb.ToString();
    }

    private string ObservationJson()
    {
        // TODO: 用 battle / player1 的真实字段替换下面示例
        float dist = 0f, hpSelf = 100f, hpEnemy = 100f, gauge = 0f;
        return "{\"dist\":[" + F(dist) + "],\"hp_self\":[" + F(hpSelf) +
               "],\"hp_enemy\":[" + F(hpEnemy) + "],\"gauge\":[" + F(gauge) + "]}";
    }

    private string TeleopJson()
    {
        // TODO: 若接入主臂遥操作，返回当前主臂映射出的 keys[10]；否则全 0
        return "[0,0,0,0,0,0,0,0,0,0]";
    }

    private string HelloFrame()
    {
        // obs_spec/act_spec 应与 Python 的 Space.to_spec() 一致
        string obsSpec = "{\"type\":\"dict\",\"spaces\":{" +
            "\"dist\":{\"type\":\"box\",\"dim\":1,\"low\":[0.0],\"high\":[10.0]}," +
            "\"hp_self\":{\"type\":\"box\",\"dim\":1,\"low\":[0.0],\"high\":[100.0]}," +
            "\"hp_enemy\":{\"type\":\"box\",\"dim\":1,\"low\":[0.0],\"high\":[100.0]}," +
            "\"gauge\":{\"type\":\"box\",\"dim\":1,\"low\":[0.0],\"high\":[100.0]}}}";
        string actSpec = "{\"type\":\"multibinary\",\"n\":10}";
        string scene = "{\"scene_id\":\"arena_01\",\"convention\":\"unity_lh_yup\",\"unit_scale\":1.0," +
                       "\"frames\":{},\"arena_bounds\":{},\"ext\":{}}";  // TODO: 填真实坐标系
        return "{\"type\":\"hello\",\"protocol\":\"" + Protocol +
               "\",\"obs_spec\":" + obsSpec + ",\"act_spec\":" + actSpec + ",\"scene\":" + scene + "}";
    }

    // ---- TODO 钩子：按你的游戏实现 ----
    private void ResetRound() { /* 调 BattleSystem 重开回合 */ }
    private void StepOneFrame() { /* 多数情况下留空，Unity 自行推进 */ }
    private double ReadReward() { return 0.0; }
    private bool ReadDone() { return false; }
    private Dictionary<string, object> ReadInfo() { return EmptyInfo(); }
    private Dictionary<string, object> EmptyInfo()
    {
        return new Dictionary<string, object> {
            {"win", false}, {"ko", false},
            {"damage_dealt", 0.0}, {"damage_taken", 0.0}, {"intervened", false}
        };
    }

    private void Send(string json, IPEndPoint to)
    {
        byte[] b = Encoding.UTF8.GetBytes(json);
        try { _udp.Send(b, b.Length, to); } catch { }
    }

    private static string F(float v) => v.ToString(System.Globalization.CultureInfo.InvariantCulture);
}
