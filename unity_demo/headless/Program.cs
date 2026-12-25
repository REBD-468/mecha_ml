// 不开 Unity 运行同一套对战规则与桥接（自动化测试、快速训练用）。
//     dotnet run --project unity_demo/headless -c Release -- [端口] [种子]
using System;
using System.Text.Json;
using MechaDemo;

int port = args.Length > 0 ? int.Parse(args[0]) : 50101;
int seed = args.Length > 1 ? int.Parse(args[1]) : 0;
var options = new JsonSerializerOptions { IncludeFields = true };
var session = new BridgeSession(seed);
using var server = new UdpServer(port);
Console.WriteLine($"mecha demo (headless) port={server.Port}");
while (true)
{
    if (!server.TryTake(out Packet p, -1)) continue;
    BridgeRequest m;
    try { m = JsonSerializer.Deserialize<BridgeRequest>(p.Json, options); }
    catch (JsonException) { continue; }
    string reply = session.Handle(m);
    while (reply == null && session.Pending) reply = session.Tick();
    if (reply != null) server.Send(reply, p.From);
}
