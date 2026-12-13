# Zybo Z7 VDMA / HDMI Reference Design - Linux Validation

**Platform:** Digilent Zybo Z7-10 | **Tools:** Vivado 2026.1, Vitis 2026.1, CMake, ARM GNU Toolchain | **Host:** Ubuntu Linux

## Overview

This project documents the reconstruction, compatibility troubleshooting, and hardware launch validation of a Digilent open-source HDMI/VDMA reference design. It was performed independently of the Autonomous Explorer Car project to establish a known working build and execution baseline before introducing a camera pipeline, frame-buffer access, and custom image-processing logic into the main system.

The reference hardware and application originate from Digilent. My contribution was adapting the existing design to the Linux development environment, resolving toolchain and launch issues, rebuilding the hardware and software, and validating application execution on the Zynq Cortex-A9. This is not a claim of original authorship of the reference design or its VDMA IP.

## Engineering problem, approach, and result

| Pillar | Description |
| --- | --- |
| Problem | Integrating an unverified video subsystem into a working embedded system would introduce multiple potential failure points, including IP compatibility, DDR access, video clocks, and software configuration. |
| Approach | Reconstruct and validate the third-party reference design in an isolated workspace, upgrade compatible IP, export a new hardware platform, rebuild its application, and resolve Linux library and ELF launch issues. |
| Result | Successfully generated a bitstream, exported a hardware platform, compiled and linked the reference application, and launched it on the Cortex-A9 using the 2026.1 toolchain. |

## 1. Reference architecture

The following is a conceptual view of the reference video infrastructure, not an exact Vivado block-design schematic.

```mermaid
flowchart LR
    IN[HDMI input] --> STREAM[AXI4-Stream video]
    STREAM --> VDMA[AXI VDMA]
    VDMA <-->|Frame-buffer transfers| DDR[DDR memory]
    VDMA --> OUT[Video output / HDMI]
    PS[Zynq Cortex-A9] -. Configuration and status .-> VDMA
```

The reference design provides a baseline for understanding the division of responsibilities between processor software, video-streaming infrastructure, and DDR frame buffers. AXI4-Lite is used for configuration and status rather than carrying the high-bandwidth pixel stream.

## 2. Development environment

| Component | Configuration |
| --- | --- |
| Host | Ubuntu Linux |
| Hardware | Digilent Zybo Z7-10 / Zynq-7000 |
| Processor target | `ps7_cortexa9_0` |
| FPGA tools | Vivado 2026.1 |
| Software tools | Vitis 2026.1, CMake, `arm-none-eabi-gcc` |
| Launch method | JTAG, bare-metal debug, FSBL initialization |
| Application | `Zybo-Z7-10-HDMI.elf` |

The paths below reflect the tested workspace. Adjust them for a different installation.

## 3. Isolate and inspect the reference project

The reference repository was cloned separately from the main car repository to avoid mixing third-party source code, dependencies, and generated build artifacts.

```text
~/Documents/
├── Explorer_Car_Project/
└── Zybo_Z7_HDMI_Reference/
    ├── hw/
    ├── sw/
    └── os/
```

Initialize the reference repository's required submodules:

```bash
cd ~/Documents/Zybo_Z7_HDMI_Reference
git submodule update --init --recursive
```

Inspect the hardware source tree:

```bash
find ./hw -name '*.xpr'
ls -la hw hw/proj
```

The original checkout did not contain a generated `.xpr` file. Instead, the hardware directory contained source files and project reconstruction scripts:

```text
hw/
├── hw_handoff/
├── proj/
├── repo/
├── scripts/
├── src/
└── project_info.tcl
```

The initially empty `proj/` directory indicated that the Vivado project needed to be reconstructed from the version-controlled design sources.

## 4. Configure Vivado and resolve Linux compatibility

Load the Vivado environment and verify the executable being used:

```bash
source /home/henry/xilinx/2026.1/Vivado/settings64.sh
which vivado
```

Observed executable:

```text
/home/henry/xilinx/2026.1/Vivado/bin/vivado
```

### Troubleshooting: missing legacy shared libraries

Vivado initially failed to launch because the Linux host lacked `libncurses.so.5`. The runtime dependencies were inspected with:

```bash
ldconfig -p | grep -E 'libncurses\.so\.5|libtinfo\.so\.5'
```

A local compatibility directory was created, and the required legacy `libncurses5` and `libtinfo5` package contents were extracted into it without replacing system libraries.

```bash
mkdir -p ~/vivado-compat
```

Expected local library files:

```text
~/vivado-compat/lib/x86_64-linux-gnu/libncurses.so.5
~/vivado-compat/lib/x86_64-linux-gnu/libtinfo.so.5
```

Once the libraries were present, the search path was configured for the current shell session:

```bash
export LD_LIBRARY_PATH="$HOME/vivado-compat/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
vivado
```

Vivado launched successfully after this change. The command is a session-specific workaround, not a requirement to replace or globally downgrade Ubuntu's libraries. The exact legacy package versions and package sources were not recorded in these notes.

## 5. Reconstruct and rebuild the FPGA design

The project was reconstructed through the reference design's Tcl script. In the Vivado Tcl Console:

```tcl
set argv ""
source /home/henry/Documents/Zybo_Z7_HDMI_Reference/hw/scripts/checkout.tcl
```

The generated Vivado project was created under `hw/proj/`.

Because the reference design originated from an earlier Vivado release, IP compatibility was checked and IP blocks were upgraded where required. The hardware was then processed through the standard build flow:

```text
Reference sources and Tcl scripts
        ↓
Reconstructed Vivado project
        ↓
IP compatibility checks and updates
        ↓
Block design validation
        ↓
Synthesis → Implementation → Bitstream
```

**Validation result:** bitstream generation completed successfully.

This step confirmed that the reference hardware could be reconstructed from its source-controlled design rather than relying on an older generated project.

## 6. Export a new Vitis hardware platform

The newly generated hardware was exported as an XSA with the bitstream included. A new Vitis platform was created from that XSA to keep the software hardware description consistent with the rebuilt FPGA design.

The hardware handoff supplies the information Vitis needs for the processing-system configuration, hardware IP, address map, processor target, and bitstream.

This avoids relying on an older exported platform that might no longer match the upgraded Vivado design.

## 7. Inspect and build the reference application

The original software was inspected before reuse:

```bash
find sw -maxdepth 4 -type f | head -80
find sw \( -iname '*.c' -o -iname '*.h' \) -type f
```

The application includes the following components:

```text
video_demo.c / video_demo.h
├── display_ctrl/     # Display configuration
├── video_capture/    # Video capture
├── dynclk/           # Dynamic clock configuration
├── intc/             # Interrupt handling
└── timer_ps/         # Processor-side timer support
```

The supplied software also contained CMake configuration and linker files:

```text
CMakeLists.txt
UserConfig.cmake
lscript.ld
```

A new Vitis application component named `linux_VDMA_software` was created using the newly generated platform and the Digilent reference source directory.

The software build flow was:

```text
Reference C source → CMake → ARM GNU cross-compiler → Linker → ELF
```

The final executable was:

```text
Zybo-Z7-10-HDMI.elf
```

**Validation result:** the application compiled and linked successfully using the ARM cross-compilation workflow.

## 8. Configure the hardware launch

The Vitis launch configuration was set to the Cortex-A9 target:

| Setting | Selected value |
| --- | --- |
| Processor | `ps7_cortexa9_0` |
| Target setup mode | Baremetal Debug |
| Board initialization | FSBL |
| Program Device | Enabled |
| Application | `Zybo-Z7-10-HDMI.elf` |

The generated First Stage Boot Loader was located with:

```bash
find ~/Documents/Zybo_Z7_HDMI_Reference -iname '*fsbl*.elf'
```

The exported platform's FSBL was selected:

```text
.../export/linux_VDMA_platform/sw/boot/fsbl.elf
```

The FSBL initialization supports bringing up the Zynq processing system and DDR before application execution.

### Troubleshooting: incorrect ELF launch path

The Vitis application component name was different from the CMake-generated executable name:

| Item | Name |
| --- | --- |
| Vitis application component | `linux_VDMA_software` |
| Incorrect launch target | `linux_VDMA_software.elf` |
| Actual generated executable | `Zybo-Z7-10-HDMI.elf` |

The launch configuration initially pointed to a nonexistent ELF. Selecting the actual CMake build output resolved the mismatch.

**Validation result:** the application successfully launched on the Cortex-A9.

## 9. Validation results and troubleshooting summary

| Validation milestone | Result |
| --- | --- |
| Git submodules retrieved and source tree inspected | Completed |
| Vivado 2026.1 launched after local library workaround | Passed |
| Tcl project reconstruction | Passed |
| IP compatibility check and required updates | Completed |
| Synthesis, implementation, bitstream generation | Passed |
| New XSA and Vitis platform created | Completed |
| CMake compilation and ELF linking | Passed |
| FSBL and correct application ELF selected | Completed |
| Cortex-A9 hardware launch | Passed |
| Independent HDMI image-quality, frame-rate and sustained VDMA throughput measurements | Not recorded in this validation log |

The documented result establishes a successful **build-to-hardware-execution baseline**. A successful application launch alone does not prove HDMI output quality, lossless frame transfers, or a particular frame rate; those require separate measurements or demonstration evidence.

### Engineering issues resolved

| Issue | Diagnosis | Resolution |
| --- | --- | --- |
| No `.xpr` project in initial clone | Reference repository stored sources and reconstruction scripts | Rebuilt project using `checkout.tcl` |
| Vivado failed to launch | Missing legacy shared library | Used local compatibility libraries and a shell-specific search path |
| Older reference hardware configuration | IP and platform artifacts created for an earlier tool release | Checked/upgraded IP and exported a fresh XSA |
| Vitis could not locate application ELF | Component name differed from CMake output | Selected the actual generated ELF in launch settings |

## 10. Relationship to the Autonomous Explorer Car

This validation was performed before video integration into the car, at a stage when the existing project had already verified a simpler path:

```text
Cortex-A9 → AXI4-Lite → Custom FPGA IP → GPIO
```

Adding the VDMA, DDR, video interfaces, AXI4-Stream, and clock domains together would make it difficult to isolate failures. The independent reference build provided a safer starting point for evaluating which subsystems could be reused.

The later car project uses STM32 sensing/motor control, UART communication, and Zybo-side camera/CNN processing. Those later milestones and their latency measurements belong to the main autonomous project, not to this reference-design validation.

Potential reusable elements from the reference design include:

- VDMA and DDR frame-buffer access.
- AXI high-performance memory interfaces.
- AXI4-Stream video paths and video timing.
- HDMI infrastructure where required by the target design.
- A reproducible hardware export and embedded software build workflow.

Custom image-processing logic should be validated separately from the baseline video infrastructure. The independent FPGA-accelerated Sobel project is also distinct from this reference validation; its acceleration results are not attributed to the Digilent reference design.

## 11. Engineering takeaways

- Establish an independently tested baseline before integrating a complex subsystem.
- Inspect source trees and generated artifacts rather than assuming a project is ready to build.
- Keep hardware exports, IP versions, software platforms, and launch configuration consistent.
- Use local environment configuration to isolate toolchain dependencies.
- Verify the actual generated executable instead of assuming it matches the application component name.
- Distinguish successful build and launch validation from quantitative functional and performance testing.

## Attribution and related work

The original HDMI/VDMA hardware and software reference design is provided by **Digilent**. Retain the upstream license, notices, and attribution when redistributing source code. The exact upstream repository URL and revision were not supplied in the validation notes and should be added when known.

- [Autonomous Safety System](https://github.com/pngo250199/zybo_with_cnn) - main embedded integration and CNN project.
- [FPGA-Accelerated Video Imaging](https://github.com/pngo250199/Hardware-software-co-design-with-FPGAs) - separate C, NEON, and FPGA Sobel benchmarking project.
- [Engineering portfolio](https://pngo250199.github.io/) - project overview and supporting evidence.
