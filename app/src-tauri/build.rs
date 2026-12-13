fn main() {
    println!("cargo:rerun-if-env-changed=RAMI_VERSION"); // the version the window shows and updates from
    tauri_build::build()
}
