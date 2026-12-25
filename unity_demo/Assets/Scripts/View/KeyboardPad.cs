// 键盘 → keys[10]。用 IMGUI 事件读键，新旧两套输入系统设置下都能工作，不需要改工程设置。
using System.Collections.Generic;
using UnityEngine;

namespace MechaDemo
{
    public sealed class KeyboardPad
    {
        // 下标与线协议一致；Fire5 / Fire6 / 上 / 下 也会上报，只是本 demo 的规则没有用到
        static readonly KeyCode[][] Map =
        {
            new[] { KeyCode.J }, new[] { KeyCode.K }, new[] { KeyCode.L }, new[] { KeyCode.I },
            new[] { KeyCode.U }, new[] { KeyCode.O },
            new[] { KeyCode.W, KeyCode.UpArrow }, new[] { KeyCode.S, KeyCode.DownArrow },
            new[] { KeyCode.A, KeyCode.LeftArrow }, new[] { KeyCode.D, KeyCode.RightArrow },
        };

        readonly HashSet<KeyCode> _held = new HashSet<KeyCode>();
        readonly HashSet<KeyCode> _pressedThisFrame = new HashSet<KeyCode>();
        readonly HashSet<KeyCode> _tapped = new HashSet<KeyCode>();     // 上次采样后按过的键，短按不会漏

        public void OnGuiEvent(Event e)
        {
            if (e.keyCode == KeyCode.None) return;
            if (e.type == EventType.KeyDown)
            {
                if (_held.Add(e.keyCode)) { _pressedThisFrame.Add(e.keyCode); _tapped.Add(e.keyCode); }
            }
            else if (e.type == EventType.KeyUp) _held.Remove(e.keyCode);
        }

        public void Poll() { if (!Application.isFocused) _held.Clear(); }   // 失焦后收不到松键事件
        public bool Pressed(KeyCode k) { return _pressedThisFrame.Contains(k); }
        public void EndFrame() { _pressedThisFrame.Clear(); }

        /// <summary>取当前按键（含上次采样以来的短按）。</summary>
        public int[] Sample()
        {
            int[] keys = Keys.None();
            for (int i = 0; i < Map.Length; i++)
                foreach (KeyCode k in Map[i])
                    if (_held.Contains(k) || _tapped.Contains(k)) keys[i] = 1;
            _tapped.Clear();
            return keys;
        }
    }
}
