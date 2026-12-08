import math
import tkinter as tk
from tkinter import messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

AU_M = 149597870700.0      # 1 Astronomical Unit in meters
EARTH_R = 6371000.0        # Earth radius (m)
EARTH_SOI = 924000000.0    # Earth SOI radius (~924,000 km)
MOON_SMA = 384399000.0     # Lunar semi-major axis (m)
MOON_R = 1737400.0         # Moon radius (m)
MOON_SOI = 66100000.0      # Moon SOI radius (~66,100 km)
MIN_LEO_ALT = 160000.0     # Minimum safe periapsis altitude (m)

BODIES = {
    "Sun": {
        "mu": 1.3271244e20,
        "radius_m": 696340000.0,
        "soi_m": AU_M * 40.0,
        "sma_au": 0.0,
        "angle_deg": 0.0,
        "color": "#e5b54b",
    },
    "Mercury": {
        "mu": 2.2032e13,
        "radius_m": 2439700.0,
        "soi_m": 112000000.0,
        "sma_au": 0.387,
        "angle_deg": 32.0,
        "color": "#94a3b8",
    },
    "Venus": {
        "mu": 3.24859e14,
        "radius_m": 6051800.0,
        "soi_m": 616000000.0,
        "sma_au": 0.723,
        "angle_deg": 128.0,
        "color": "#fbbf24",
    },
    "Earth": {
        "mu": 3.986e14,
        "radius_m": 6371000.0,
        "soi_m": 924000000.0,
        "sma_au": 1.000,
        "angle_deg": 0.0,
        "color": "#00e5ff",
    },
    "Mars": {
        "mu": 4.282837e13,
        "radius_m": 3389500.0,
        "soi_m": 576000000.0,
        "sma_au": 1.524,
        "angle_deg": 215.0,
        "color": "#f97316",
    },
    "Jupiter": {
        "mu": 1.26686534e17,
        "radius_m": 69911000.0,
        "soi_m": 48200000000.0,
        "sma_au": 5.204,
        "angle_deg": 74.0,
        "color": "#d97706",
    },
    "Saturn": {
        "mu": 3.7931187e16,
        "radius_m": 58232000.0,
        "soi_m": 54800000000.0,
        "sma_au": 9.582,
        "angle_deg": 162.0,
        "color": "#facc15",
    },
    "Uranus": {
        "mu": 5.793939e15,
        "radius_m": 25362000.0,
        "soi_m": 51800000000.0,
        "sma_au": 19.201,
        "angle_deg": 250.0,
        "color": "#2dd4bf",
    },
    "Neptune": {
        "mu": 6.836529e15,
        "radius_m": 24622000.0,
        "soi_m": 86600000000.0,
        "sma_au": 30.047,
        "angle_deg": 310.0,
        "color": "#38bdf8",
    },
}

PLANET_ORDER = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]
FOCUS_ORDER = ["Earth", "Moon", "Sun"] + PLANET_ORDER

MU = BODIES["Earth"]["mu"]
SUN_MU = BODIES["Sun"]["mu"]

# Modern Futuristic Saudi Orbital Command Palette (Obsidian, Cyan, Najdi Gold)
BG_VOID = "#05080d"
BG_PANEL = "#0b121c"
BG_CARD = "#101a28"
BG_INPUT = "#070c14"
BORDER_DIM = "#1e324a"
BORDER_ACCENT = "#e5b54b"
TEXT_PRIMARY = "#f1f5f9"
TEXT_MUTED = "#7c93ad"
ACCENT_GOLD = "#e5b54b"
ACCENT_CYAN = "#00e5ff"
ACCENT_EMERALD = "#10b981"
ACCENT_CRIMSON = "#ef4444"
ACCENT_STEEL = "#93c5fd"

zoom_level = 1.0
last_plot_state = None
last_orbit_info = None
circularization_vis = None
dragging_handle = False
_syncing_slider = False


def get_primary_physics(focus_body):
    if focus_body == "Moon":
        return (4.9048695e12, MOON_R, MOON_SOI)
    info = BODIES[focus_body]
    return (info["mu"], info["radius_m"], info["soi_m"])


def get_min_safe_alt_m(focus_body):
    if focus_body == "Sun":
        return 500000000.0
    if focus_body == "Moon":
        return 10000.0
    return MIN_LEO_ALT


def get_moon_local_pos_m(moon_angle_deg=90.0):
    rad = math.radians(moon_angle_deg)
    return (MOON_SMA * math.cos(rad), MOON_SMA * math.sin(rad))


def update_hud_badges(soi_status=None, soi_color=ACCENT_CYAN):
    lbl_zoom_val.config(text=f"{1.0 / zoom_level:.2f}x")
    lbl_mode_val.config(text=view_mode_var.get().upper())
    lbl_focus_val.config(text=focus_body_var.get().upper())
    lbl_burn_val.config(text=burn_dir_var.get().upper())
    if soi_status is not None:
        lbl_soi_val.config(text=soi_status, fg=soi_color)


def zoom_in():
    global zoom_level
    zoom_level = max(0.01, zoom_level / 1.4)
    update_hud_badges()
    refresh_last_plot()


def zoom_out():
    global zoom_level
    zoom_level = min(50.0, zoom_level * 1.4)
    update_hud_badges()
    refresh_last_plot()


def reset_zoom():
    global zoom_level
    zoom_level = 1.0
    update_hud_badges()
    refresh_last_plot()


def on_focus_change(_=None):
    global circularization_vis, zoom_level
    circularization_vis = None
    zoom_level = 1.0
    focus_body = focus_body_var.get()
    p_mu, p_r, _ = get_primary_physics(focus_body)

    default_alt = max(get_min_safe_alt_m(focus_body), p_r * 0.25)
    default_r = p_r + default_alt
    v_circ = math.sqrt(p_mu / default_r)
    entry_dv.delete(0, tk.END)
    entry_dv.insert(0, f"{v_circ * 1.15:.0f}")

    update_hud_badges()
    calculate_orbit()


def refresh_last_plot():
    update_hud_badges()
    if last_plot_state is not None:
        state = dict(last_plot_state)
        state["moon_angle_deg"] = moon_angle_var.get()
        state["focus_body"] = focus_body_var.get()
        plot_orbit(**state)
    else:
        calculate_orbit()


def circularize_burn():
    """Calculates, logs, and visually renders circularization for any focused body."""
    global circularization_vis
    if last_orbit_info is None:
        messagebox.showinfo("No Trajectory", "Compute a trajectory first.")
        return

    focus_body = focus_body_var.get()
    p_mu, p_r, p_soi = get_primary_physics(focus_body)
    r_eval = last_orbit_info["r_eval_m"]
    a = last_orbit_info["a_m"]

    if a is not None and a < 0:
        append_log(f"[BURN // CIRCULARIZE] REJECTED — Hyperbolic trajectory around {focus_body.upper()}.\n")
        return

    if r_eval > p_soi:
        append_log(f"[BURN // CIRCULARIZE] REJECTED — Outside {focus_body.upper()} SOI.\n")
        return

    min_r = p_r + get_min_safe_alt_m(focus_body)
    r_target = max(min(r_eval, p_soi * 0.9), min_r)
    pos_local_m = (0.0, r_target)

    v_circ = math.sqrt(p_mu / r_target)
    v_curr_sq = max(p_mu * ((2.0 / r_target) - (1.0 / a)), 0.0)
    v_curr = math.sqrt(v_curr_sq)
    dv_circ = abs(v_circ - v_curr)

    circularization_vis = {
        "r_target_m": r_target,
        "pos_local_m": pos_local_m,
        "body_name": focus_body,
        "dv_circ": dv_circ,
    }

    append_log(
        f"[BURN // {focus_body.upper()} SOI] dV = {dv_circ:,.1f} m/s "
        f"(r={r_target/1000:,.0f} km | {v_curr:,.1f} -> {v_circ:,.1f} m/s)\n"
    )
    refresh_last_plot()


def append_log(msg):
    tag = "gold"
    upper_msg = msg.upper()
    if "REJECTED" in upper_msg or "ALERT" in upper_msg or "EXIT" in upper_msg:
        tag = "alert"
    elif "INTERCPT" in upper_msg or "LCH POS" in upper_msg:
        tag = "cyan"
    elif "NOMINAL" in upper_msg or "BURN //" in upper_msg:
        tag = "emerald"

    text_results.insert(tk.END, msg, tag)
    text_results.see(tk.END)


def write_telemetry_block(output):
    text_results.delete("1.0", tk.END)
    for line in output.splitlines(keepends=True):
        upper_line = line.upper()
        if "INTERCPT" in upper_line or "LCH POS" in upper_line:
            text_results.insert(tk.END, line, "cyan")
        elif "NOMINAL" in upper_line:
            text_results.insert(tk.END, line, "emerald")
        elif "ALERT" in upper_line or "EXIT" in upper_line or "RE-ENTRY" in upper_line:
            text_results.insert(tk.END, line, "alert")
        elif "KSA-CMD //" in line or "---" in line or "STATUS:" in upper_line:
            text_results.insert(tk.END, line, "gold")
        else:
            text_results.insert(tk.END, line, "normal")
    text_results.see(tk.END)


def sample_trajectory_points_m(primary_r, primary_soi, a, r_apoapsis, ecc=0.0, escaped_soi=False):
    pts = []
    if a is not None and a > 0 and r_apoapsis is not None:
        r_periapsis = primary_r
        c = a - r_periapsis
        b = math.sqrt(max(a ** 2 - c ** 2, 0.0))
        center_y = r_apoapsis - a
        steps = 600
        for i in range(steps + 1):
            t = 2.0 * math.pi * i / steps
            px = b * math.cos(t)
            py = center_y + a * math.sin(t)
            dist = math.hypot(px, py)
            if dist > primary_soi and escaped_soi:
                scale = primary_soi / dist
                px *= scale
                py *= scale
            pts.append((px, py))
    elif a is not None and a < 0:
        p = a * (1.0 - (ecc ** 2))
        asymptote_nu = math.acos(-1.0 / ecc)
        if escaped_soi:
            cos_nu_soi = max(-1.0, min(1.0, ((p / primary_soi) - 1.0) / ecc))
            nu_limit = min(asymptote_nu * 0.99, math.acos(cos_nu_soi))
        else:
            nu_limit = asymptote_nu * 0.85

        steps = 450
        for i in range(steps + 1):
            nu = -nu_limit + (2.0 * nu_limit * i / steps)
            denom = 1.0 + ecc * math.cos(nu)
            if denom <= 1e-4:
                continue
            r_m = p / denom
            if r_m < 0:
                continue
            if escaped_soi and r_m > primary_soi:
                r_m = primary_soi
            angle = (-math.pi / 2.0) + nu
            pts.append((r_m * math.cos(angle), r_m * math.sin(angle)))
    return pts


def compute_heliocentric_orbit_au(focus_body, burn_dir="Prograde", v_inf=0.0, r_apoapsis=None, primary_r=EARTH_R, primary_mu=MU):
    """Computes heliocentric points (in AU) and heliocentric semi-major axis (m) for any focus body."""
    if focus_body == "Sun":
        r_peri = max(primary_r + get_min_safe_alt_m("Sun"), AU_M * 0.1)
        if r_apoapsis is not None and r_apoapsis > r_peri:
            r_apo = r_apoapsis
        else:
            v_circ_peri = math.sqrt(SUN_MU / r_peri)
            sign = 1.0 if burn_dir == "Prograde" else -1.0
            v0 = max(v_circ_peri + sign * max(v_inf, 1000.0), 1000.0)
            inv_a = (2.0 / r_peri) - ((v0 ** 2) / SUN_MU)
            if inv_a <= 1e-20:
                r_apo = r_peri * 6.0
            else:
                a_tmp = 1.0 / inv_a
                r_apo = max(r_peri * 1.1, (2.0 * a_tmp) - r_peri)

        a_sun_m = 0.5 * (r_peri + r_apo)
        p_sun_m = (2.0 * r_peri * r_apo) / (r_peri + r_apo)
        ecc_sun = (r_apo - r_peri) / (r_apo + r_peri)

        pts_au = []
        steps = 480
        for i in range(steps + 1):
            nu = -math.pi + (2.0 * math.pi * i / steps)
            denom = 1.0 + ecc_sun * math.cos(nu)
            if denom <= 1e-4:
                continue
            r_au = (p_sun_m / denom) / AU_M
            pts_au.append((r_au * math.cos(nu), r_au * math.sin(nu)))
        if pts_au:
            pts_au.append(pts_au[0])
        return pts_au, a_sun_m

    start_au = BODIES[focus_body]["sma_au"] if focus_body in BODIES and BODIES[focus_body]["sma_au"] > 0 else 1.0
    start_rad = math.radians(BODIES[focus_body]["angle_deg"]) if focus_body in BODIES else 0.0
    r0_m = start_au * AU_M
    v_circ_sun = math.sqrt(SUN_MU / r0_m)

    sign = 1.0 if burn_dir == "Prograde" else -1.0
    transfer_boost = sign * (v_inf if v_inf > 0 else min(v_circ_sun * 0.15, 4500.0))
    v0 = max(v_circ_sun + transfer_boost, 1000.0)
    inv_a = (2.0 / r0_m) - ((v0 ** 2) / SUN_MU)
    if abs(inv_a) < 1e-20:
        a_sun_m = r0_m * 10.0
        ecc_sun = 0.0
        p_sun_m = r0_m
    else:
        a_sun_m = 1.0 / inv_a
        p_sun_m = r0_m * (2.0 - (r0_m / a_sun_m))
        ecc_sun = math.sqrt(max(0.0, 1.0 - (p_sun_m / a_sun_m)))

    pts_au = []
    if ecc_sun < 1.0:
        cos_nu0 = max(-1.0, min(1.0, ((p_sun_m / r0_m) - 1.0) / max(ecc_sun, 1e-9)))
        nu0 = math.acos(cos_nu0)
        steps = 480
        for i in range(steps + 1):
            nu = -math.pi + (2.0 * math.pi * i / steps)
            denom = 1.0 + ecc_sun * math.cos(nu)
            if denom <= 1e-4:
                continue
            r_au = (p_sun_m / denom) / AU_M
            ang = start_rad + (nu - nu0)
            pts_au.append((r_au * math.cos(ang), r_au * math.sin(ang)))
        if pts_au:
            pts_au.append(pts_au[0])
    else:
        ecc_h = max(ecc_sun, 1.0001)
        nu_asym = math.acos(-1.0 / ecc_h) * 0.85
        cos_nu0 = max(-1.0, min(1.0, ((p_sun_m / r0_m) - 1.0) / ecc_h))
        nu0 = math.acos(cos_nu0)
        steps = 400
        for i in range(steps + 1):
            nu = -nu_asym + (2.0 * nu_asym * i / steps)
            denom = 1.0 + ecc_h * math.cos(nu)
            if denom <= 1e-3:
                continue
            r_au = (p_sun_m / denom) / AU_M
            if r_au < 0 or r_au > 45.0:
                continue
            ang = start_rad + (nu - nu0)
            pts_au.append((r_au * math.cos(ang), r_au * math.sin(ang)))

    return pts_au, a_sun_m


def evaluate_planetary_intercepts(pts_au, a_sun_m=None):
    """Checks closest approach, SOI intercepts, and required planet launch phase angle."""
    intercepts = []
    nearest = None
    nearest_dist_au = float("inf")

    for name in PLANET_ORDER:
        info = BODIES[name]
        r_planet_m = info["sma_au"] * AU_M
        curr_angle_deg = info["angle_deg"] % 360.0
        px_au = info["sma_au"] * math.cos(math.radians(curr_angle_deg))
        py_au = info["sma_au"] * math.sin(math.radians(curr_angle_deg))
        soi_au = info["soi_m"] / AU_M

        min_d_au = float("inf")
        closest_xy = None
        for x_au, y_au in pts_au:
            d_au = math.hypot(x_au - px_au, y_au - py_au)
            if d_au < min_d_au:
                min_d_au = d_au
                closest_xy = (x_au, y_au)

        launch_angle_deg = None
        lead_deg = None
        launch_pt_au = None
        if closest_xy is not None and r_planet_m > 0:
            intercept_angle_deg = math.degrees(math.atan2(closest_xy[1], closest_xy[0])) % 360.0
            if a_sun_m is not None and a_sun_m > 0:
                t_transfer_s = math.pi * math.sqrt((a_sun_m ** 3) / SUN_MU)
            else:
                r_mean_m = max(math.hypot(closest_xy[0], closest_xy[1]) * AU_M, r_planet_m)
                t_transfer_s = math.pi * math.sqrt((r_mean_m ** 3) / SUN_MU)

            omega_planet_deg_s = math.degrees(math.sqrt(SUN_MU / (r_planet_m ** 3)))
            planet_travel_deg = omega_planet_deg_s * t_transfer_s
            launch_angle_deg = (intercept_angle_deg - planet_travel_deg) % 360.0
            lead_deg = (launch_angle_deg - curr_angle_deg + 180.0) % 360.0 - 180.0
            launch_pt_au = (
                info["sma_au"] * math.cos(math.radians(launch_angle_deg)),
                info["sma_au"] * math.sin(math.radians(launch_angle_deg)),
            )

        record = {
            "planet": name,
            "dist_km": (min_d_au * AU_M) / 1000.0,
            "soi_km": info["soi_m"] / 1000.0,
            "enters_soi": min_d_au <= soi_au,
            "pt_au": closest_xy,
            "launch_angle_deg": launch_angle_deg,
            "lead_deg": lead_deg,
            "launch_pt_au": launch_pt_au,
        }

        if min_d_au < nearest_dist_au:
            nearest_dist_au = min_d_au
            nearest = record

        if min_d_au <= soi_au:
            intercepts.append(record)

    return intercepts, nearest


def on_orbit_handle_slider(val):
    global _syncing_slider, circularization_vis
    if _syncing_slider:
        return
    focus_body = focus_body_var.get()
    p_mu, p_r, _ = get_primary_physics(focus_body)
    r_apo_m = max(float(val) * 1e6, p_r + get_min_safe_alt_m(focus_body))
    a_m = 0.5 * (p_r + r_apo_m)
    v_peri = math.sqrt(max(p_mu * ((2.0 / p_r) - (1.0 / a_m)), 100.0))
    circularization_vis = None
    entry_dv.delete(0, tk.END)
    entry_dv.insert(0, f"{v_peri:.0f}")
    burn_dir_var.set("Prograde")
    calculate_orbit()


def on_canvas_press(event):
    global dragging_handle
    if event.inaxes != ax or view_mode_var.get() != "SOI & Local Frame":
        return
    if event.xdata is None or event.ydata is None:
        return
    if last_plot_state is None or last_plot_state.get("r_apoapsis") is None:
        return

    apo_km = last_plot_state["r_apoapsis"] / 1000.0
    hx, hy = 0.0, apo_km
    xlim = ax.get_xlim()
    tol = (xlim[1] - xlim[0]) * 0.08
    if math.hypot(event.xdata - hx, event.ydata - hy) <= tol:
        dragging_handle = True


def on_canvas_motion(event):
    global _syncing_slider, circularization_vis
    if not dragging_handle or event.inaxes != ax:
        return
    if event.xdata is None or event.ydata is None:
        return

    focus_body = focus_body_var.get()
    p_mu, p_r, p_soi = get_primary_physics(focus_body)

    dist_km = max(math.hypot(event.xdata, event.ydata), (p_r + get_min_safe_alt_m(focus_body)) / 1000.0)
    dist_km = min(dist_km, (p_soi * 1.15) / 1000.0)
    r_apo_m = dist_km * 1000.0
    a_m = 0.5 * (p_r + r_apo_m)
    v_peri = math.sqrt(max(p_mu * ((2.0 / p_r) - (1.0 / a_m)), 100.0))

    circularization_vis = None
    _syncing_slider = True
    apo_slider_var.set(min(max(dist_km / 1000.0, 0.1), 500000.0))
    _syncing_slider = False

    entry_dv.delete(0, tk.END)
    entry_dv.insert(0, f"{v_peri:.0f}")
    burn_dir_var.set("Prograde")
    calculate_orbit()


def on_canvas_release(event):
    global dragging_handle
    dragging_handle = False


def evaluate_lunar_encounter(points_m, moon_angle_deg):
    mx, my = get_moon_local_pos_m(moon_angle_deg)
    min_dist = float("inf")
    closest_pt = None

    for px, py in points_m:
        d = math.hypot(px - mx, py - my)
        if d < min_dist:
            min_dist = d
            closest_pt = (px, py)

    return {
        "enters_soi": min_dist <= MOON_SOI,
        "min_dist_km": min_dist / 1000.0,
        "closest_pt_m": closest_pt,
    }


def calculate_orbit():
    global last_plot_state, last_orbit_info, _syncing_slider
    try:
        raw_speed = float(entry_dv.get())
    except ValueError:
        messagebox.showerror("INPUT ERROR", "Enter numeric velocity / Delta-V in m/s.")
        return

    if raw_speed <= 0:
        messagebox.showwarning("RANGE WARNING", "Velocity must be greater than 0 m/s.")
        return

    burn_dir = burn_dir_var.get()
    focus_body = focus_body_var.get()
    moon_angle_deg = moon_angle_var.get()
    p_mu, p_r, p_soi = get_primary_physics(focus_body)
    v_circ_primary = math.sqrt(p_mu / p_r)

    if burn_dir == "Retrograde":
        speed = max(v_circ_primary - raw_speed, 100.0)
    else:
        speed = raw_speed

    inv_a = (2.0 / p_r) - ((speed ** 2) / p_mu)
    soi_km = p_soi / 1000.0

    if inv_a <= 0:
        v_esc = math.sqrt(2.0 * p_mu / p_r)
        v_inf = math.sqrt(max((speed ** 2) - (v_esc ** 2), 0.0))
        a_hyper = -p_mu / (v_inf ** 2) if v_inf > 0 else -1.0
        ecc = 1.0 + (p_r * (v_inf ** 2) / p_mu)

        p = a_hyper * (1.0 - (ecc ** 2))
        cos_nu_soi = ((p / p_soi) - 1.0) / ecc
        escaped_soi = (ecc >= 1.0) and (-1.0 <= cos_nu_soi <= 1.0)
        theta_inf = math.acos(-1.0 / ecc)

        pts_m = sample_trajectory_points_m(p_r, p_soi, a_hyper, None, ecc=ecc, escaped_soi=escaped_soi)
        pts_au, a_sun_m = compute_heliocentric_orbit_au(
            focus_body, burn_dir=burn_dir, v_inf=v_inf, r_apoapsis=None, primary_r=p_r, primary_mu=p_mu
        )
        intercepts, nearest = evaluate_planetary_intercepts(pts_au, a_sun_m=a_sun_m)

        last_orbit_info = {"r_eval_m": p_soi * 1.1 if escaped_soi else p_r, "a_m": a_hyper}
        lunar_enc = evaluate_lunar_encounter(pts_m, moon_angle_deg) if focus_body == "Earth" else {"enters_soi": False, "min_dist_km": float("inf")}

        update_hud_badges(
            soi_status="INTERCEPT" if intercepts else ("ESCAPE" if escaped_soi else "HYPERBOLIC"),
            soi_color=ACCENT_CYAN if intercepts else (ACCENT_CRIMSON if escaped_soi else ACCENT_GOLD)
        )

        output = (
            f"KSA-CMD // {focus_body.upper()} HYPERBOLIC\n"
            "-------------------------------------\n"
            f"VECTOR:   {burn_dir.upper()} [{focus_body.upper()}]\n"
            f"VELOCITY: {speed:,.1f} m/s\n"
            f"V_ESC:    {v_esc:,.1f} m/s\n"
            f"V_INF:    {v_inf:,.1f} m/s\n"
            f"ECCENT.:  {ecc:.3f}\n"
            f"ASYMPT.:  {math.degrees(theta_inf):.1f} deg\n"
        )
        if intercepts:
            for item in intercepts:
                output += f"INTERCPT: {item['planet'].upper()} ({item['dist_km']:,.0f} km)\n"
                if item["launch_angle_deg"] is not None:
                    output += (
                        f"LCH POS:  {item['planet'].upper()} @ {item['launch_angle_deg']:.1f} deg "
                        f"({item['lead_deg']:+.1f} deg)\n"
                    )
        elif nearest:
            output += f"NEAREST:  {nearest['planet'].upper()} ({nearest['dist_km']:,.0f} km)\n"
        output += f"\nSTATUS:   {'EXITS ' + focus_body.upper() + ' SOI' if escaped_soi else 'BOUND HYPERBOLA'}\n"

        write_telemetry_block(output)
        last_plot_state = dict(
            primary_r=p_r, primary_mu=p_mu, primary_soi=p_soi,
            a=a_hyper, r_apoapsis=None, ecc=ecc, escaped_soi=escaped_soi,
            v_inf=v_inf, burn_dir=burn_dir, moon_angle_deg=moon_angle_deg, focus_body=focus_body,
        )
        plot_orbit(**last_plot_state)
        return

    a = 1.0 / inv_a
    r_periapsis = p_r
    r_apoapsis = (2.0 * a) - r_periapsis
    ecc = (r_apoapsis - r_periapsis) / (r_apoapsis + r_periapsis)

    _syncing_slider = True
    apo_slider_var.set(min(max(r_apoapsis / 1e6, 0.1), 500000.0))
    _syncing_slider = False

    periapsis_alt_km = (r_periapsis - p_r) / 1000.0
    apoapsis_alt_km = (r_apoapsis - p_r) / 1000.0
    a_km = a / 1000.0
    period_hr = (2.0 * math.pi * math.sqrt((a ** 3) / p_mu)) / 3600.0
    exits_soi = r_apoapsis >= p_soi

    pts_m = sample_trajectory_points_m(p_r, p_soi, a, r_apoapsis, ecc=ecc, escaped_soi=exits_soi)
    pts_au, a_sun_m = compute_heliocentric_orbit_au(
        focus_body, burn_dir=burn_dir, v_inf=0.0, r_apoapsis=r_apoapsis, primary_r=p_r, primary_mu=p_mu
    )
    intercepts, nearest = evaluate_planetary_intercepts(pts_au, a_sun_m=a_sun_m)

    last_orbit_info = {"r_eval_m": r_apoapsis, "a_m": a}
    lunar_enc = evaluate_lunar_encounter(pts_m, moon_angle_deg) if focus_body == "Earth" else {"enters_soi": False, "min_dist_km": float("inf")}

    min_safe_alt_km = get_min_safe_alt_m(focus_body) / 1000.0
    if periapsis_alt_km < min_safe_alt_km:
        update_hud_badges(soi_status="RE-ENTRY / IMPACT", soi_color=ACCENT_CRIMSON)
        write_telemetry_block(
            f"FOCUS:    {focus_body.upper()}\n"
            f"VECTOR:   {burn_dir.upper()}\n"
            f"VELOCITY: {speed:,.1f} m/s\n"
            f"PERIAPS.: {periapsis_alt_km:,.1f} km\n"
            "ALERT: SURFACE / ATMOSPHERE\nINTERSECTION DETECTED.\n"
        )
        last_plot_state = dict(
            primary_r=p_r, primary_mu=p_mu, primary_soi=p_soi,
            a=a, r_apoapsis=r_apoapsis, ecc=ecc, escaped_soi=exits_soi,
            burn_dir=burn_dir, moon_angle_deg=moon_angle_deg, focus_body=focus_body,
        )
        plot_orbit(**last_plot_state)
        return

    if intercepts:
        status = "PLANET SOI INTERCEPT"
        update_hud_badges(soi_status="INTERCEPT", soi_color=ACCENT_CYAN)
    elif exits_soi:
        status = f"EXITS {focus_body.upper()} SOI"
        update_hud_badges(soi_status="SOI EXIT", soi_color=ACCENT_CRIMSON)
    elif lunar_enc.get("enters_soi"):
        status = "AL-QAMAR SOI INTERCEPT"
        update_hud_badges(soi_status="QAMAR SOI", soi_color=ACCENT_GOLD)
    else:
        status = f"NOMINAL {focus_body.upper()} ORBIT"
        update_hud_badges(soi_status="NOMINAL", soi_color=ACCENT_EMERALD)

    output = (
        f"KSA-CMD // {focus_body.upper()} TELEMETRY\n"
        "-------------------------------------\n"
        f"VECTOR:   {burn_dir.upper()} [{focus_body.upper()}]\n"
        f"VELOCITY: {speed:,.1f} m/s\n"
        f"SMA:      {a_km:,.1f} km\n"
        f"ECCENT.:  {ecc:.3f}\n"
        f"PERIAPS.: {periapsis_alt_km:,.1f} km\n"
        f"APOAPS.:  {apoapsis_alt_km:,.1f} km\n"
        f"PERIOD:   {period_hr:.2f} hr\n"
        f"SOI RAD:  {soi_km:,.0f} km\n"
    )
    if lunar_enc.get("enters_soi"):
        output += f"QAMAR CPA:{lunar_enc['min_dist_km']:,.0f} km\n"
    if intercepts:
        for item in intercepts:
            output += f"INTERCPT: {item['planet'].upper()} ({item['dist_km']:,.0f} km)\n"
            if item["launch_angle_deg"] is not None:
                output += (
                    f"LCH POS:  {item['planet'].upper()} @ {item['launch_angle_deg']:.1f} deg "
                    f"({item['lead_deg']:+.1f} deg)\n"
                )
    elif nearest:
        output += f"NEAREST:  {nearest['planet'].upper()} ({nearest['dist_km']:,.0f} km)\n"
    output += f"\nSTATUS:   {status}\n"

    write_telemetry_block(output)
    last_plot_state = dict(
        primary_r=p_r, primary_mu=p_mu, primary_soi=p_soi,
        a=a, r_apoapsis=r_apoapsis, ecc=ecc, escaped_soi=exits_soi,
        burn_dir=burn_dir, moon_angle_deg=moon_angle_deg, focus_body=focus_body,
    )
    plot_orbit(**last_plot_state)


def plot_solar_system(focus_body="Earth", burn_dir="Prograde", v_inf=0.0, r_apoapsis=None, primary_r=EARTH_R, primary_mu=MU):
    ax.add_patch(plt.Circle((0.0, 0.0), 0.14, color=ACCENT_GOLD, label="SHAMS (SOL)"))
    ax.text(0.18, 0.18, "SHAMS", color=ACCENT_GOLD, fontsize=8, family="monospace")

    max_extent_au = 2.5
    for name in PLANET_ORDER:
        info = BODIES[name]
        sma_au = info["sma_au"]
        color = info["color"]
        is_focused = (name == focus_body)

        ax.add_patch(plt.Circle(
            (0.0, 0.0), sma_au, color=color,
            linestyle="-" if is_focused else "--",
            linewidth=1.6 if is_focused else 0.9,
            fill=False, alpha=0.92 if is_focused else 0.45
        ))

        rad = math.radians(info["angle_deg"])
        px = sma_au * math.cos(rad)
        py = sma_au * math.sin(rad)
        size = 0.11 if name not in ("Jupiter", "Saturn") else 0.18
        ax.add_patch(plt.Circle(
            (px, py), size, color=color,
            label=name.upper() if name in ("Earth", "Mars", "Jupiter", "Saturn") else None
        ))
        tag = f"{name.upper()} [LOCK]" if is_focused else name.upper()
        ax.text(px * 1.04, py * 1.04, tag, color=color, fontsize=8, family="monospace")

        if is_focused and sma_au > 0:
            max_extent_au = max(2.5, sma_au * 1.25)

    pts_au, a_sun_m = compute_heliocentric_orbit_au(
        focus_body, burn_dir=burn_dir, v_inf=v_inf, r_apoapsis=r_apoapsis, primary_r=primary_r, primary_mu=primary_mu
    )
    if pts_au:
        ox = [x for x, _ in pts_au]
        oy = [y for _, y in pts_au]
        ax.plot(ox, oy, color=ACCENT_CYAN, linewidth=2.2, label="FLIGHT VECTOR")
        peak_au = max(max(abs(x) for x in ox), max(abs(y) for y in oy))
        max_extent_au = max(max_extent_au, min(peak_au * 1.15, 36.0))

        intercepts, _ = evaluate_planetary_intercepts(pts_au, a_sun_m=a_sun_m)
        for idx, item in enumerate(intercepts):
            if item["pt_au"] is not None:
                ix, iy = item["pt_au"]
                ax.plot(
                    [ix], [iy], marker="*", markersize=11,
                    color=ACCENT_CYAN,
                    label=f"{item['planet'].upper()} INTERCEPT" if idx == 0 else None
                )
                ax.text(
                    ix + 0.08, iy + 0.08, f"{item['planet'].upper()} INT",
                    color=ACCENT_CYAN, fontsize=8, family="monospace"
                )
            if item["launch_pt_au"] is not None:
                lx, ly = item["launch_pt_au"]
                ax.plot(
                    [lx], [ly], marker="o", markersize=8,
                    markerfacecolor="none", markeredgecolor=ACCENT_GOLD, markeredgewidth=1.8,
                    label=f"{item['planet'].upper()} LAUNCH POS" if idx == 0 else None
                )
                ax.text(
                    lx + 0.08, ly - 0.14,
                    f"{item['planet'].upper()} LCH ({item['launch_angle_deg']:.0f} deg)",
                    color=ACCENT_GOLD, fontsize=8, family="monospace"
                )

    limit = max_extent_au * zoom_level
    ax.set_xlim(-limit, limit)
    ax.set_ylim(-limit, limit)
    ax.set_xlabel("HELIOCENTRIC X // AU", color=TEXT_MUTED, fontsize=8, family="monospace")
    ax.set_ylabel("HELIOCENTRIC Y // AU", color=TEXT_MUTED, fontsize=8, family="monospace")
    ax.set_title(f"NEOM-TUP HELIO RADAR // LOCK: {focus_body.upper()}", color=ACCENT_GOLD, fontsize=10, pad=10, family="monospace")


def plot_orbit(primary_r=EARTH_R, primary_mu=MU, primary_soi=EARTH_SOI,
               a=None, r_apoapsis=None, ecc=0.0, escaped_soi=False, v_inf=0.0,
               burn_dir="Prograde", moon_angle_deg=90.0, focus_body="Earth"):
    ax.clear()

    if view_mode_var.get() == "Solar System Map":
        plot_solar_system(
            focus_body=focus_body, burn_dir=burn_dir, v_inf=v_inf,
            r_apoapsis=r_apoapsis, primary_r=primary_r, primary_mu=primary_mu
        )
    else:
        soi_km = primary_soi / 1000.0
        body_r_km = primary_r / 1000.0
        focus_col = BODIES[focus_body]["color"] if focus_body in BODIES else ACCENT_STEEL

        if focus_body != "Sun":
            ax.add_patch(plt.Circle(
                (0.0, 0.0), soi_km, color=ACCENT_CRIMSON, linestyle=":",
                linewidth=1.5, fill=False, label=f"{focus_body.upper()} SOI"
            ))
        ax.add_patch(plt.Circle(
            (0.0, 0.0), body_r_km, color=focus_col, label=focus_body.upper()
        ))

        if focus_body == "Earth":
            moon_orbit_km = MOON_SMA / 1000.0
            moon_soi_km = MOON_SOI / 1000.0
            moon_marker_r_km = max(MOON_R / 1000.0, moon_orbit_km * 0.025)
            mx_m, my_m = get_moon_local_pos_m(moon_angle_deg)
            mx_km, my_km = mx_m / 1000.0, my_m / 1000.0

            ax.add_patch(plt.Circle(
                (0.0, 0.0), moon_orbit_km, color=TEXT_MUTED, linestyle="--",
                linewidth=1.2, fill=False, label="AL-QAMAR ORBIT"
            ))
            ax.add_patch(plt.Circle(
                (mx_km, my_km), moon_soi_km, color=ACCENT_CYAN, linestyle="-.",
                linewidth=1.2, fill=False, label="AL-QAMAR SOI"
            ))
            ax.add_patch(plt.Circle((mx_km, my_km), moon_marker_r_km, color=ACCENT_GOLD, label="AL-QAMAR"))

        max_extent_km = body_r_km * 3.0 if focus_body == "Sun" else max(soi_km * 0.35, body_r_km * 2.5)

        pts_m = sample_trajectory_points_m(primary_r, primary_soi, a, r_apoapsis, ecc=ecc, escaped_soi=escaped_soi)
        if pts_m:
            x_km = [px / 1000.0 for px, _ in pts_m]
            y_km = [py / 1000.0 for _, py in pts_m]
            label_txt = "HYPERBOLA" if (a is not None and a < 0) else "ORBIT TRACE"
            ax.plot(x_km, y_km, color=ACCENT_CYAN, linewidth=2.1, label=label_txt)

            peak_r_km = max(math.hypot(x, y) for x, y in zip(x_km, y_km))
            cap_km = peak_r_km * 1.15 if focus_body == "Sun" else min(peak_r_km * 1.15, soi_km * 1.35)
            max_extent_km = max(max_extent_km, cap_km)

            if focus_body == "Earth":
                lunar_enc = evaluate_lunar_encounter(pts_m, moon_angle_deg)
                if lunar_enc["enters_soi"] and lunar_enc["closest_pt_m"] is not None:
                    ax.plot(
                        [lunar_enc["closest_pt_m"][0] / 1000.0],
                        [lunar_enc["closest_pt_m"][1] / 1000.0],
                        marker="*", markersize=9, color=ACCENT_GOLD, label="QAMAR INTERCEPT"
                    )

            if a is not None and a > 0 and r_apoapsis is not None:
                apo_km = r_apoapsis / 1000.0
                ax.plot(
                    [0.0], [apo_km], marker="D", markersize=7,
                    color=TEXT_PRIMARY, markeredgecolor=ACCENT_GOLD,
                    label="APOAPSIS HANDLE"
                )
            elif a is not None and a < 0 and escaped_soi:
                asymptote_nu = math.acos(-1.0 / ecc)
                p = a * (1.0 - (ecc ** 2))
                cos_nu_soi = max(-1.0, min(1.0, ((p / primary_soi) - 1.0) / ecc))
                nu_limit = min(asymptote_nu * 0.99, math.acos(cos_nu_soi))
                dir_angle = (-math.pi / 2.0) + nu_limit
                ext_len = soi_km * 0.35
                start_x = soi_km * math.cos(dir_angle)
                start_y = soi_km * math.sin(dir_angle)
                end_x = start_x + ext_len * math.cos(dir_angle)
                end_y = start_y + ext_len * math.sin(dir_angle)

                ax.annotate(
                    "", xy=(end_x, end_y), xytext=(start_x, start_y),
                    arrowprops=dict(arrowstyle="->", color=ACCENT_CYAN, lw=2)
                )
                ax.plot([start_x], [start_y], marker="o", markersize=6, color=ACCENT_CRIMSON, label="SOI EXIT")
                max_extent_km = soi_km * 1.4

        if circularization_vis is not None and circularization_vis["body_name"] == focus_body:
            r_circ_km = circularization_vis["r_target_m"] / 1000.0
            bx_km = circularization_vis["pos_local_m"][0] / 1000.0
            by_km = circularization_vis["pos_local_m"][1] / 1000.0
            ax.add_patch(plt.Circle(
                (0.0, 0.0), r_circ_km, color=ACCENT_EMERALD, linestyle="--",
                linewidth=1.6, fill=False, label="CIRCULAR RING"
            ))
            ax.plot([bx_km], [by_km], marker="o", markersize=7, color=ACCENT_EMERALD, label="CIRC BURN")

        limit = max_extent_km * zoom_level
        ax.set_xlim(-limit, limit)
        ax.set_ylim(-limit, limit)
        ax.set_xlabel("LOCAL X // km", color=TEXT_MUTED, fontsize=8, family="monospace")
        ax.set_ylabel("LOCAL Y // km", color=TEXT_MUTED, fontsize=8, family="monospace")
        ax.set_title(f"KSA-CMD // {focus_body.upper()} SECTOR TELEMETRY", color=ACCENT_GOLD, fontsize=10, pad=10, family="monospace")

    ax.set_aspect("equal")
    ax.set_facecolor(BG_PANEL)
    fig.patch.set_facecolor(BG_PANEL)
    ax.grid(True, linestyle=":", color="#17283d", alpha=0.85)
    ax.tick_params(colors=TEXT_MUTED, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color(BORDER_DIM)

    legend = ax.legend(
        loc="upper right", facecolor=BG_CARD, edgecolor=BORDER_DIM,
        labelcolor=TEXT_PRIMARY, fontsize=8, framealpha=0.95
    )
    if legend:
        legend.get_frame().set_linewidth(1.0)

    canvas.draw()


def make_card(parent, title):
    card = tk.Frame(
        parent, bg=BG_CARD, highlightbackground=BORDER_DIM,
        highlightthickness=1, padx=12, pady=7
    )
    card.pack(fill=tk.X, pady=(0, 7))
    tk.Label(
        card, text=title, font=("Consolas", 9, "bold"),
        bg=BG_CARD, fg=ACCENT_GOLD
    ).pack(anchor="w", pady=(0, 3))
    return card


# --- Root Window ---
root = tk.Tk()
root.title("NEOM-TUP // SAUDI ORBITAL COMMAND STATION")
root.geometry("1160x830")
root.minsize(980, 720)
root.config(bg=BG_VOID)

# Top Header Bar (Najdi Gold + Futuristic Slate Accent)
header_bar = tk.Frame(
    root, bg=BG_PANEL, highlightbackground=ACCENT_GOLD,
    highlightthickness=1, padx=18, pady=10
)
header_bar.pack(side=tk.TOP, fill=tk.X)

tk.Label(
    header_bar, text="◈ NEOM-TUP // SAUDI ORBITAL COMMAND", font=("Consolas", 13, "bold"),
    bg=BG_PANEL, fg=ACCENT_GOLD
).pack(side=tk.LEFT)

tk.Label(
    header_bar, text="  //  VISION 2030 DEEP-SPACE & BALLISTICS SUITE",
    font=("Consolas", 9), bg=BG_PANEL, fg=TEXT_MUTED
).pack(side=tk.LEFT, padx=(6, 0))

hud_strip = tk.Frame(header_bar, bg=BG_PANEL)
hud_strip.pack(side=tk.RIGHT)


def make_hud_pill(parent, label_text, initial_val, val_color):
    box = tk.Frame(
        parent, bg=BG_CARD, highlightbackground=BORDER_DIM,
        highlightthickness=1, padx=8, pady=3
    )
    box.pack(side=tk.LEFT, padx=(6, 0))
    tk.Label(box, text=label_text, font=("Consolas", 8), bg=BG_CARD, fg=TEXT_MUTED).pack(side=tk.LEFT)
    val_lbl = tk.Label(box, text=initial_val, font=("Consolas", 8, "bold"), bg=BG_CARD, fg=val_color)
    val_lbl.pack(side=tk.LEFT, padx=(4, 0))
    return val_lbl


lbl_mode_val = make_hud_pill(hud_strip, "FRAME:", "SOI & LOCAL FRAME", ACCENT_CYAN)
lbl_focus_val = make_hud_pill(hud_strip, "TARGET:", "EARTH", ACCENT_GOLD)
lbl_burn_val = make_hud_pill(hud_strip, "VEC:", "PROGRADE", ACCENT_CYAN)
lbl_zoom_val = make_hud_pill(hud_strip, "MAG:", "1.00x", TEXT_PRIMARY)
lbl_soi_val = make_hud_pill(hud_strip, "STATE:", "NOMINAL", ACCENT_EMERALD)

# Main Workspace Split
main_container = tk.Frame(root, bg=BG_VOID, padx=14, pady=14)
main_container.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

left_frame = tk.Frame(main_container, bg=BG_VOID, width=340)
left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
left_frame.pack_propagate(False)

right_frame = tk.Frame(
    main_container, bg=BG_PANEL, highlightbackground=BORDER_DIM,
    highlightthickness=1, padx=8, pady=8
)
right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

# 1. Trajectory & Focus Card
card_traj = make_card(left_frame, "◈ [01] TARGETING & BALLISTIC CONTROL")

top_sel_row = tk.Frame(card_traj, bg=BG_CARD)
top_sel_row.pack(fill=tk.X, pady=(0, 5))

left_sel = tk.Frame(top_sel_row, bg=BG_CARD)
left_sel.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 6))

right_sel = tk.Frame(top_sel_row, bg=BG_CARD)
right_sel.pack(side=tk.LEFT, expand=True, fill=tk.X)

tk.Label(left_sel, text="RADAR FRAME", font=("Consolas", 8, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor="w")
view_mode_var = tk.StringVar(value="SOI & Local Frame")
view_menu = tk.OptionMenu(
    left_sel, view_mode_var, "SOI & Local Frame", "Solar System Map",
    command=lambda _: refresh_last_plot()
)
view_menu.config(
    bg=BG_INPUT, fg=TEXT_PRIMARY, activebackground=BG_PANEL,
    activeforeground=ACCENT_CYAN, highlightthickness=1,
    highlightbackground=BORDER_DIM, relief=tk.FLAT, font=("Consolas", 9)
)
view_menu["menu"].config(bg=BG_PANEL, fg=TEXT_PRIMARY, activebackground=BG_CARD, activeforeground=ACCENT_CYAN)
view_menu.pack(fill=tk.X, pady=(2, 0))

tk.Label(right_sel, text="FOCUS BODY", font=("Consolas", 8, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor="w")
focus_body_var = tk.StringVar(value="Earth")
focus_menu = tk.OptionMenu(
    right_sel, focus_body_var, *FOCUS_ORDER,
    command=on_focus_change
)
focus_menu.config(
    bg=BG_INPUT, fg=TEXT_PRIMARY, activebackground=BG_PANEL,
    activeforeground=ACCENT_CYAN, highlightthickness=1,
    highlightbackground=BORDER_DIM, relief=tk.FLAT, font=("Consolas", 9)
)
focus_menu["menu"].config(bg=BG_PANEL, fg=TEXT_PRIMARY, activebackground=BG_CARD, activeforeground=ACCENT_CYAN)
focus_menu.pack(fill=tk.X, pady=(2, 0))

tk.Label(card_traj, text="BURN VECTOR", font=("Consolas", 8, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor="w")
burn_dir_var = tk.StringVar(value="Prograde")
dir_frame = tk.Frame(card_traj, bg=BG_CARD)
dir_frame.pack(anchor="w", pady=(2, 4))

for mode in ("Prograde", "Retrograde"):
    tk.Radiobutton(
        dir_frame, text=mode.upper(), variable=burn_dir_var, value=mode,
        bg=BG_CARD, fg=TEXT_PRIMARY, selectcolor=BG_INPUT,
        activebackground=BG_CARD, activeforeground=ACCENT_CYAN,
        font=("Consolas", 9), command=update_hud_badges
    ).pack(side=tk.LEFT, padx=(0, 12))

tk.Label(card_traj, text="AL-QAMAR PHASE ANGLE (DEG)", font=("Consolas", 8, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor="w")
moon_angle_var = tk.DoubleVar(value=90.0)
tk.Scale(
    card_traj, from_=0, to=360, resolution=1, orient=tk.HORIZONTAL,
    variable=moon_angle_var, bg=BG_CARD, fg=ACCENT_GOLD,
    troughcolor=BG_INPUT, highlightthickness=0, bd=0,
    command=lambda _: refresh_last_plot()
).pack(fill=tk.X, pady=(0, 3))

tk.Label(card_traj, text="APOAPSIS HANDLE (x1,000 km)", font=("Consolas", 8, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor="w")
apo_slider_var = tk.DoubleVar(value=42.0)
tk.Scale(
    card_traj, from_=0.1, to=500000, resolution=10, orient=tk.HORIZONTAL,
    variable=apo_slider_var, bg=BG_CARD, fg=ACCENT_CYAN,
    troughcolor=BG_INPUT, highlightthickness=0, bd=0,
    command=on_orbit_handle_slider
).pack(fill=tk.X, pady=(0, 3))

tk.Label(card_traj, text="VELOCITY / DELTA-V (m/s)", font=("Consolas", 8, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor="w")
entry_dv = tk.Entry(
    card_traj, font=("Consolas", 10, "bold"), bg=BG_INPUT, fg=ACCENT_CYAN,
    insertbackground=ACCENT_CYAN, relief=tk.FLAT, highlightthickness=1,
    highlightbackground=BORDER_DIM, highlightcolor=BORDER_ACCENT
)
entry_dv.pack(anchor="w", fill=tk.X, pady=(2, 6), ipady=3)
entry_dv.insert(0, "10850")

btn_row = tk.Frame(card_traj, bg=BG_CARD)
btn_row.pack(fill=tk.X)

tk.Button(
    btn_row, text="COMPUTE", font=("Consolas", 9, "bold"),
    bg="#0284c7", fg=TEXT_PRIMARY, activebackground="#0369a1",
    activeforeground=TEXT_PRIMARY, relief=tk.FLAT, padx=10, pady=5,
    command=calculate_orbit
).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 6))

tk.Button(
    btn_row, text="CIRCULARIZE", font=("Consolas", 9, "bold"),
    bg="#047857", fg=TEXT_PRIMARY, activebackground="#065f46",
    activeforeground=TEXT_PRIMARY, relief=tk.FLAT, padx=10, pady=5,
    command=circularize_burn
).pack(side=tk.LEFT, expand=True, fill=tk.X)

# 2. Optical Zoom Card
card_zoom = make_card(left_frame, "◈ [02] OPTICS MAGNIFICATION")
zoom_row = tk.Frame(card_zoom, bg=BG_CARD)
zoom_row.pack(fill=tk.X)

for text, cmd, bg_col in (
    ("MAG +", zoom_in, "#0f3d3e"),
    ("MAG -", zoom_out, "#4c151b"),
    ("ZERO", reset_zoom, "#1a293d"),
):
    tk.Button(
        zoom_row, text=text, font=("Consolas", 9, "bold"),
        bg=bg_col, fg=TEXT_PRIMARY, activebackground=BORDER_DIM,
        activeforeground=ACCENT_GOLD, relief=tk.FLAT, pady=4,
        command=cmd
    ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

# 3. Telemetry & Maneuver Log Card
card_log = tk.Frame(
    left_frame, bg=BG_CARD, highlightbackground=ACCENT_GOLD,
    highlightthickness=2, padx=12, pady=8
)
card_log.pack(fill=tk.BOTH, expand=True)

log_header = tk.Frame(card_log, bg=BG_CARD)
log_header.pack(fill=tk.X, pady=(0, 4))

tk.Label(
    log_header, text="◈ [03] TELEMETRY & BURN LOG", font=("Consolas", 9, "bold"),
    bg=BG_CARD, fg=ACCENT_GOLD
).pack(side=tk.LEFT)

tk.Label(
    log_header, text="KSA TELEMETRY", font=("Consolas", 8, "bold"),
    bg="#29200a", fg=ACCENT_GOLD, padx=6, pady=1
).pack(side=tk.RIGHT)

text_results = tk.Text(
    card_log, font=("Consolas", 10), bg="#050911", fg=TEXT_PRIMARY,
    insertbackground=ACCENT_CYAN, relief=tk.FLAT, highlightthickness=1,
    highlightbackground=ACCENT_GOLD, padx=9, pady=8, wrap=tk.WORD
)
text_results.pack(fill=tk.BOTH, expand=True)

text_results.tag_config("normal", foreground=TEXT_PRIMARY, font=("Consolas", 10))
text_results.tag_config("gold", foreground=ACCENT_GOLD, font=("Consolas", 10, "bold"))
text_results.tag_config("cyan", foreground=ACCENT_CYAN, font=("Consolas", 10, "bold"))
text_results.tag_config("emerald", foreground=ACCENT_EMERALD, font=("Consolas", 10, "bold"))
text_results.tag_config("alert", foreground=ACCENT_CRIMSON, font=("Consolas", 10, "bold"))

# Matplotlib Plot Setup & Drag Events
fig, ax = plt.subplots(figsize=(6, 6))
fig.patch.set_facecolor(BG_PANEL)
ax.set_facecolor(BG_PANEL)
ax.tick_params(colors=TEXT_MUTED, labelsize=8)
for spine in ax.spines.values():
    spine.set_color(BORDER_DIM)

canvas = FigureCanvasTkAgg(fig, master=right_frame)
canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
canvas.mpl_connect("button_press_event", on_canvas_press)
canvas.mpl_connect("motion_notify_event", on_canvas_motion)
canvas.mpl_connect("button_release_event", on_canvas_release)

calculate_orbit()
root.mainloop()