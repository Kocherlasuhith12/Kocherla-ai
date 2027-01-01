fn main() {
    // Without this, a new icon does not get into the program until tauri.conf.json changes too.
    println!("cargo:rerun-if-changed=icons/icon.ico");
    // The overlay window's commands; capabilities/overlay.json allows them for that window only.
    let commands = &["overlay_layout", "main_visible", "open_main", "set_background", "quit_app"];
    tauri_build::try_build(
        tauri_build::Attributes::new().app_manifest(tauri_build::AppManifest::new().commands(commands)),
    )
    .expect("failed to run the tauri build script");
}
