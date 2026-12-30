//! Read the validated ABI manifest from each staged module in argument order.
#![forbid(unsafe_code)]

use serde::Serialize;
use slew_plugin::Plugin;
use std::{
    env, fs,
    io::{self, Write},
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut output = io::BufWriter::new(io::stdout().lock());
    for path in env::args_os().skip(1) {
        let plugin = Plugin::load(&fs::read(&path)?)?;
        let manifest = plugin.manifest();
        if manifest.version != env!("CARGO_PKG_VERSION") {
            return Err(format!("{path:?} Describe version differs from the workspace").into());
        }
        manifest.serialize(&mut serde_json::Serializer::new(&mut output))?;
        writeln!(output)?;
    }
    output.flush()?;
    Ok(())
}
