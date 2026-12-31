import {
  Navigation,
  ButtonItem,
  DropdownItem,
  PanelSection,
  PanelSectionRow,
  SliderField,
  ToggleField,
  staticClasses,
} from "@decky/ui";
import { addEventListener, callable, definePlugin, removeEventListener, toaster } from "@decky/api";
import { useEffect, useState } from "react";
import { FaGamepad } from "react-icons/fa";
import { startTopbar, stopTopbar, updateTopbar } from "./topbar";
import { toggleKeyboard } from "./keyboard";

type Status = {
  present: boolean;
  battery: number;
  charging: boolean;
  firmware: string;
  light_mode: number;
  brightness: number;
  gyro_output: number;
  gyro_activation: number;
  error: string;
};

const getStatus = callable<[], Status>("get_status");
const setLight = callable<[mode: number, brightness: number], boolean>("set_light");
const setGyroMouse = callable<[on: boolean], boolean>("set_gyro_mouse");
const logUi = callable<[msg: string], void>("log_ui");
type Btn = { key: string; action: string; detail: string };
const getButtons = callable<[], Btn[]>("get_buttons");
const setButton = callable<[key: string, action: string], boolean>("set_button");
const ACTIONS: [string, string][] = [
  ["none", "Normal"],
  ["qam", "Quick access menu"],
  ["menu", "Steam menu"],
  ["keyboard", "On-screen keyboard"],
];

const MODES = ["Off", "Solid", "Breathing", "Phantom", "Streamer", "Radar"];
const ACTIVATION = ["off", "toggled by a button", "while a button is held", "always on"];

function batteryColor(b: number) {
  return b < 0 ? "#888" : b <= 15 ? "#e0533d" : b <= 30 ? "#e0b23a" : "#3ccb7f";
}

function BatteryBar({ s }: { s: Status }) {
  const pct = Math.max(0, s.battery);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: "10px", width: "100%" }}>
      <div style={{ flex: 1, height: "12px", borderRadius: "6px", background: "#2a2e37", overflow: "hidden" }}>
        <div style={{ width: `${pct}%`, height: "100%", background: batteryColor(s.battery) }} />
      </div>
      <div style={{ minWidth: "64px", textAlign: "right", fontWeight: 600 }}>
        {s.battery >= 0 ? `${s.battery}%` : "—"}
        {s.charging ? " ⚡" : ""}
      </div>
    </div>
  );
}

function Content() {
  const [s, setS] = useState<Status | null>(null);
  const [busy, setBusy] = useState(false);
  const [bright, setBright] = useState(50);
  const [btns, setBtns] = useState<Btn[]>([]);
  const loadButtons = async () => setBtns(await getButtons());

  const refresh = async () => {
    const st = await getStatus();
    setS(st);
    updateTopbar(st.battery, st.charging, st.present, batteryColor(st.battery));
    if (st.present) setBright(st.brightness);
  };
  useEffect(() => {
    refresh();
    loadButtons();
    const id = setInterval(refresh, 15000);
    return () => clearInterval(id);
  }, []);

  const act = async (fn: () => Promise<boolean>, okMsg: string) => {
    setBusy(true);
    const ok = await fn();
    setBusy(false);
    if (!ok) toaster.toast({ title: "Tarantula Pro", body: "Failed: see the Decky log" });
    else if (okMsg) toaster.toast({ title: "Tarantula Pro", body: okMsg });
    await refresh();
  };

  if (!s) return <PanelSection><PanelSectionRow>Reading the pad…</PanelSectionRow></PanelSection>;
  if (!s.present)
    return (
      <PanelSection title="Tarantula Pro">
        <PanelSectionRow>
          <div>Tarantula Pro not found. Plug in its 2.4 GHz dongle and put the pad in XInput mode.</div>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={refresh}>Look again</ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    );

  return (
    <>
      <PanelSection title="Battery">
        <PanelSectionRow>
          <BatteryBar s={s} />
        </PanelSectionRow>
        <PanelSectionRow>
          <div style={{ fontSize: "12px", opacity: 0.7 }}>
            Firmware {s.firmware}
            {s.error ? ` · ${s.error}` : ""}
          </div>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Lights">
        <PanelSectionRow>
          <DropdownItem
            label="Effect"
            disabled={busy}
            rgOptions={MODES.map((m, i) => ({ data: i, label: m }))}
            selectedOption={s.light_mode}
            onChange={(o) => act(() => setLight(o.data, bright), "")}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField
            label="Brightness"
            value={bright}
            min={0}
            max={100}
            step={10}
            showValue
            disabled={busy}
            onChange={(v) => setBright(v)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={busy || bright === s.brightness}
            onClick={() => act(() => setLight(s.light_mode, bright), "Brightness saved")}>
            Apply brightness
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Gyro">
        <PanelSectionRow>
          <ToggleField
            label="Gyro as mouse"
            description={s.gyro_output === 4
              ? `Activation: ${ACTIVATION[s.gyro_activation] ?? s.gyro_activation} (set it in Deadband)`
              : "The pad moves the pointer with its gyro"}
            checked={s.gyro_output === 4}
            disabled={busy}
            onChange={(on) => act(() => setGyroMouse(on), on ? "Gyro as mouse on" : "Gyro as mouse off")}
          />
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Back buttons">
        {btns.map((b) => (
          <PanelSectionRow key={b.key}>
            <DropdownItem
              label={b.key}
              description={b.action === "none" && b.detail ? `Now: ${b.detail}` : undefined}
              disabled={busy}
              rgOptions={ACTIONS.map(([d, l]) => ({ data: d, label: l }))}
              selectedOption={b.action}
              onChange={(o) => {
                if (o.data === b.action) return;
                act(() => setButton(b.key, o.data), `${b.key}: ${ACTIONS.find(([d]) => d === o.data)?.[1]}`)
                  .then(loadButtons);
              }}
            />
          </PanelSectionRow>
        ))}
      </PanelSection>

      <PanelSection>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={busy} onClick={() => { refresh(); loadButtons(); }}>Refresh</ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}

// Low-battery warnings even with the panel closed.
let lastWarned = 101;
let timer: ReturnType<typeof setInterval> | undefined;
async function batteryWatch() {
  try {
    const s = await getStatus();
    updateTopbar(s.battery, s.charging, s.present, batteryColor(s.battery));
    if (!s.present || s.battery < 0 || s.charging) {
      if (s.charging) lastWarned = 101;
      return;
    }
    for (const level of [10, 20]) {
      if (s.battery <= level && lastWarned > level) {
        lastWarned = level;
        toaster.toast({
          title: "Tarantula Pro",
          body: `Battery at ${s.battery}%: time to charge`,
          critical: level === 10,
        });
        break;
      }
    }
    if (s.battery > 25) lastWarned = 101;
  } catch {
    /* plugin backend not ready yet */
  }
}

// Steam actions fired by a back button (see main.py _watch): opened from inside
// Steam's UI, so they work whatever app has the keyboard.
function onSteamAction(action: string) {
  if (action === "menu") Navigation.OpenSideMenu(1 /* SideMenu.Main */);
  else if (action === "keyboard") toggleKeyboard((m) => { logUi(m); });
  else Navigation.OpenQuickAccessMenu();
}

export default definePlugin(() => {
  const steamListener = addEventListener<[string]>("t3pro_steam", onSteamAction);
  startTopbar((m) => { logUi(m); });
  batteryWatch();
  timer = setInterval(batteryWatch, 60000);
  return {
    name: "Tarantula Pro",
    titleView: <div className={staticClasses.Title}>Tarantula Pro</div>,
    content: <Content />,
    icon: <FaGamepad />,
    onDismount() {
      if (timer) clearInterval(timer);
      removeEventListener("t3pro_steam", steamListener);
      stopTopbar();
    },
  };
});
