// UDP 收发：后台线程收包入队，游戏主线程取出处理。纯 C#，不依赖 Unity。
using System;
using System.Collections.Concurrent;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;

namespace MechaDemo
{
    public struct Packet
    {
        public string Json;
        public IPEndPoint From;
    }

    public sealed class UdpServer : IDisposable
    {
        readonly UdpClient _udp;
        readonly BlockingCollection<Packet> _inbox = new BlockingCollection<Packet>();
        volatile bool _running = true;

        /// <summary>默认只监听本机。端口被占用时抛 SocketException。</summary>
        public UdpServer(int port, bool allowLan = false)
        {
            _udp = new UdpClient(new IPEndPoint(allowLan ? IPAddress.Any : IPAddress.Loopback, port));
            new Thread(ReceiveLoop) { IsBackground = true, Name = "MechaUdp" }.Start();
        }

        public int Port { get { return ((IPEndPoint)_udp.Client.LocalEndPoint).Port; } }

        public bool TryTake(out Packet p, int timeoutMs = 0) { return _inbox.TryTake(out p, timeoutMs); }

        public void Send(string json, IPEndPoint to)
        {
            byte[] b = Encoding.UTF8.GetBytes(json);
            try { _udp.Send(b, b.Length, to); }
            catch (SocketException) { }             // 对方已退出
            catch (ObjectDisposedException) { }
        }

        void ReceiveLoop()
        {
            while (_running)
            {
                try
                {
                    var from = new IPEndPoint(IPAddress.Any, 0);
                    byte[] data = _udp.Receive(ref from);
                    _inbox.Add(new Packet { Json = Encoding.UTF8.GetString(data), From = from });
                }
                catch (ObjectDisposedException) { return; }
                catch (SocketException) { }         // Windows：上次的接收方已关闭时会报 10054，继续收即可
            }
        }

        public void Dispose()
        {
            _running = false;
            _udp.Close();
        }
    }
}
