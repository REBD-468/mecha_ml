// 用方块拼的机甲、场地和血条。只读取对战状态，不影响规则。
using UnityEngine;

namespace MechaDemo
{
    static class Shapes
    {
        public static Transform Cube(string name, Transform parent, Vector3 pos, Vector3 size, Color color)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            Object.Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localScale = size;
            go.GetComponent<Renderer>().material.color = color;
            return go.transform;
        }
    }

    static class Stage
    {
        public static void Build()
        {
            Camera cam = Camera.main;
            if (cam == null)
            {
                cam = new GameObject("Main Camera").AddComponent<Camera>();
                cam.gameObject.tag = "MainCamera";
            }
            cam.transform.position = new Vector3(0, 3.2f, -10.5f);
            cam.transform.LookAt(new Vector3(0, 1.3f, 0));
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.10f, 0.12f, 0.17f);
            if (GameObject.Find("Directional Light") == null)
            {
                Light light = new GameObject("Directional Light").AddComponent<Light>();
                light.type = LightType.Directional;
                light.transform.rotation = Quaternion.Euler(50, -30, 0);
            }
            Transform root = new GameObject("Stage").transform;
            Shapes.Cube("Floor", root, new Vector3(0, -0.1f, 0), new Vector3(13, 0.2f, 5), new Color(0.30f, 0.33f, 0.40f));
            Shapes.Cube("LeftEdge", root, new Vector3(-6, 0.15f, 0), new Vector3(0.2f, 0.3f, 5), new Color(0.90f, 0.75f, 0.20f));
            Shapes.Cube("RightEdge", root, new Vector3(6, 0.15f, 0), new Vector3(0.2f, 0.3f, 5), new Color(0.90f, 0.75f, 0.20f));
        }
    }

    sealed class MechView
    {
        readonly Transform _root, _body, _arm, _shield;
        readonly Renderer _bodyRenderer, _armRenderer;
        readonly Color _color;

        public MechView(string name, Color color)
        {
            _color = color;
            Color dark = color * 0.55f;
            _root = new GameObject(name).transform;
            Shapes.Cube("LegBack", _root, new Vector3(0, 0.45f, 0.28f), new Vector3(0.28f, 0.9f, 0.28f), dark);
            Shapes.Cube("LegFront", _root, new Vector3(0, 0.45f, -0.28f), new Vector3(0.28f, 0.9f, 0.28f), dark);
            _body = Shapes.Cube("Body", _root, new Vector3(0, 1.35f, 0), new Vector3(0.6f, 0.9f, 0.85f), color);
            Shapes.Cube("Head", _root, new Vector3(0, 2.0f, 0), new Vector3(0.38f, 0.35f, 0.38f), color);
            Shapes.Cube("Eye", _root, new Vector3(0.2f, 2.02f, 0), new Vector3(0.05f, 0.1f, 0.3f), Color.white);
            _arm = Shapes.Cube("Arm", _root, new Vector3(0.3f, 1.4f, -0.5f), new Vector3(0.6f, 0.24f, 0.24f), dark);
            _shield = Shapes.Cube("Shield", _root, new Vector3(0.6f, 1.25f, 0), new Vector3(0.1f, 1.6f, 1.2f), new Color(0.45f, 0.85f, 1f));
            _bodyRenderer = _body.GetComponent<Renderer>();
            _armRenderer = _arm.GetComponent<Renderer>();
        }

        public void Sync(Fighter f)
        {
            _root.position = new Vector3(f.X, 0, 0);
            // 倒下 / 受击后仰
            float lean = f.Hp <= 0 ? 80f : f.Phase == Phase.Hitstun ? 14f : 0f;
            _root.rotation = Quaternion.Euler(0, f.Facing > 0 ? 0 : 180, 0) * Quaternion.Euler(0, 0, lean);
            _shield.gameObject.SetActive(f.Guarding);

            // 手臂：前摇时回收，打出后伸到实际射程，再逐渐收回
            AttackSpec spec = AttackSpec.Of(f.Attack);
            float length = 0.6f;
            if (f.Phase == Phase.Windup) length = 0.35f;
            else if (f.Phase == Phase.Recover)
                length = Mathf.Lerp(0.6f, spec.Range - 0.3f, f.Timer / (float)spec.Recover);
            _arm.localScale = new Vector3(length, 0.24f, 0.24f);
            _arm.localPosition = new Vector3(length / 2f, 1.4f, -0.5f);

            Color hot = f.Attack == Attack.Special ? new Color(1f, 0.9f, 0.2f)
                      : f.Attack == Attack.Heavy ? new Color(1f, 0.45f, 0.1f) : Color.white;
            _armRenderer.material.color = f.Attack == Attack.None ? _color * 0.55f : hot;
            _bodyRenderer.material.color = f.Phase == Phase.Hitstun ? Color.white : _color;
        }
    }

    static class Hud
    {
        static GUIStyle _style;

        public static void Bar(Rect r, float value, Color color, string label)
        {
            Fill(r, new Color(0, 0, 0, 0.6f));
            Fill(new Rect(r.x + 2, r.y + 2, (r.width - 4) * Mathf.Clamp01(value), r.height - 4), color);
            if (label != null) Text(new Rect(r.x + 8, r.y, r.width, r.height), label, 16, TextAnchor.MiddleLeft);
        }

        public static void Text(Rect r, string text, int size, TextAnchor anchor)
        {
            if (_style == null) _style = new GUIStyle(GUI.skin.label);
            _style.fontSize = size;
            _style.alignment = anchor;
            _style.normal.textColor = Color.white;
            GUI.Label(r, text, _style);
        }

        static void Fill(Rect r, Color c)
        {
            Color old = GUI.color;
            GUI.color = c;
            GUI.DrawTexture(r, Texture2D.whiteTexture);
            GUI.color = old;
        }
    }
}
