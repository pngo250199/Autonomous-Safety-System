# Technical Development Environment

**Autonomous Explorer Car | STM32F103 + Zybo Z7 (Zynq-7000)**

This page documents the development workflow, integration techniques, debugging methods, and performance evaluation used to build an embedded obstacle-detection prototype. The project is developed across Ubuntu Linux and Windows using Vivado, Vitis, CMake, Git, and the ARM GNU toolchain.

My primary contributions are hardware/software integration, component-level testing, system validation, and performance optimization. I developed a lightweight CNN for independent testing and subsequently integrated and evaluated the team's CNN.

## 1. System and toolchain overview

| Component | Role |
|---|---|
| STM32F103 / Cortex-M3 | IR and ultrasonic sensing, low-level motor control |
| Zybo Z7 / Cortex-A9 | CNN inference, sensor-data processing and MOVE/STOP decisions |
| FPGA programmable logic | Camera/video infrastructure and custom AXI4-Lite GPIO validation |
| Pcam 5C, VDMA and DDR | Camera frame acquisition and buffering |
| UART | Communication between STM32 and Zybo |
| Vivado / Vitis 2026.1 | Hardware design and bare-metal software development |
| Python / TensorFlow | Independent CNN training and benchmark visualization |
| C/C++, ARM GCC, CMake | Embedded application development and optimization |
| Git / GitHub | Source control across Linux and Windows |

The current CNN inference runs in software on the Cortex-A9. NEON and FPGA acceleration of the CNN remain future work.

## 2. Linux development and terminal workflow

Ubuntu provides direct access to toolchain paths, runtime dependencies, source trees, build artifacts and serial interfaces. It is useful for diagnosing problems that are less visible through the graphical IDE.

### Loading the Vivado environment

```bash
source /home/henry/xilinx/2026.1/Vivado/settings64.sh
which vivado
```

Example result:

```text
/home/henry/xilinx/2026.1/Vivado/bin/vivado
```

The installation path is specific to my machine. Loading the environment makes the tools available in the current shell and helps ensure the intended Vivado version is selected.

### Inspecting files and reference projects

```bash
ls -la hw
ls -la hw/proj
find ~/Documents/Zybo_Z7_HDMI_Reference -name "*.xpr"
find ~/Documents/Zybo_Z7_HDMI_Reference -iname "*fsbl*.elf"
find sw -maxdepth 4 -type f | head -80
```

These commands helped identify the hardware reconstruction scripts, generated Vivado projects, Vitis application sources, and Zynq First Stage Boot Loader (FSBL) artifacts. The Digilent reference design initially contained hardware sources and reconstruction scripts rather than a generated `.xpr` file.

Example software source structure:

```text
video_demo.c
video_demo.h
CMakeLists.txt
UserConfig.cmake
display_ctrl/
video_capture/
dynclk/
intc/
timer_ps/
```

Inspecting a reference project before modifying it helps distinguish source files, generated artifacts, and dependencies.

### Shared-library troubleshooting

Vivado initially required the legacy `libncurses.so.5` library. I inspected available dependencies with:

```bash
ldconfig -p | grep -E "libncurses.so.5|libtinfo.so.5"
```

A local compatibility directory was used instead of changing the system-wide installation:

```bash
export LD_LIBRARY_PATH="$HOME/vivado-compat/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

This changes the library search path for the current shell and its child processes. The compatibility directory must contain the appropriate libraries; setting the variable alone does not install them.

### ARM cross-compiler and CMake

```bash
which arm-none-eabi-gcc
arm-none-eabi-gcc --version
```

The application executes on an ARM Cortex-A9, rather than the x86 host computer. The bare-metal ARM toolchain generates code for the embedded target. Vitis uses CMake-based software projects, including files such as:

```text
CMakeLists.txt
UserConfig.cmake
lscript.ld
```

```text
C/C++ source -> CMake configuration -> ARM cross-compiler
             -> Linker -> Application ELF -> Vitis/JTAG -> Cortex-A9
```

The linker script defines the target memory layout. The executable must be built against the appropriate hardware platform and board support configuration.

## 3. Vivado hardware/software co-design and validation

Before integrating the camera and CNN, I validated the Cortex-A9-to-FPGA communication path using a custom AXI4-Lite peripheral and physical GPIO.

```text
Cortex-A9 -> AXI4-Lite -> AXI SmartConnect -> Custom Verilog IP -> GPIO
```

The initial peripheral used the following memory map:

| Offset | Address | Function |
|---|---|---|
| `0x00` | `0x43C00000` | Read physical switches |
| `0x04` | `0x43C00004` | Write physical LEDs |

Example bare-metal register access:

```c
#include <stdint.h>
#include "xparameters.h"

int main(void)
{
    const uintptr_t base = XPAR_CUSTOMIP_0_BASEADDR;

    /* Verify the physical LED output path. */
    *(volatile uint32_t *)(base + 0x04U) = 0xFU;

    while (1) {
        uint32_t value = *(volatile uint32_t *)(base + 0x00U);
        *(volatile uint32_t *)(base + 0x04U) = value & 0xFU;
    }
}
```

The base-address macro must match the generated platform. The standalone `0xF` write was used to verify that all four LEDs could be activated. The continuous switch-to-LED loop illustrates the subsequent memory-mapped control path.

### Hardware debugging lessons

| Issue | Diagnosis and resolution |
|---|---|
| Stale custom IP | Vivado used older generated IP output. Repackage/update the IP, regenerate output products, and rebuild the bitstream. |
| `MDRV-1 Multiple Driver Nets` | Git conflict resolution left two assignments driving `S_AXI_RDATA`. Retain a single valid driver and rebuild the design. |
| Hardware/software mismatch | Check the exported hardware platform and regenerate the software platform when the hardware definition changes. |

A clean Git merge does not guarantee correct RTL. Synthesis, implementation and physical hardware testing are still necessary after integration changes.

## 4. STM32–Zybo UART integration

The system distributes work according to processor capabilities. STM32 handles low-level sensor/motor control; the Cortex-A9 handles more computationally intensive vision and decision processing.

```text
IR / Ultrasonic -> STM32 -> UART -> Zybo Cortex-A9
                                        ^
                                        |
Pcam 5C -> FPGA video path -> VDMA/DDR -> CNN
                                        |
                                        v
                                  MOVE / STOP
```

The current obstacle decision is conceptually an OR of the available obstacle indications: any asserted obstacle condition produces a STOP decision. This is decision-level combination, not a MUX or a weighted sensor-fusion algorithm.

### Serial debugging on Ubuntu

```bash
ls /dev/ttyUSB*
picocom -b 115200 /dev/ttyUSB0
```

The device name can vary depending on the USB serial adapter. In `picocom`, use `Ctrl+A` followed by `Ctrl+X` to exit.

Serial monitoring supports independent verification of messages before combining the sensor and vision processing paths. The terminal is also useful for observing classification and decision output during integration.

The STM32 firmware is treated as a validated baseline; subsequent integration work is concentrated on the Zybo side unless a firmware change is specifically required.

## 5. CNN development and embedded deployment

A lightweight CNN was trained using TensorFlow to independently test the vision processing workflow before integrating the team's model.

```text
Training images -> Python / TensorFlow -> Trained model parameters
                -> Embedded C/C++ inference -> Cortex-A9 validation
```

The integration workflow is:

1. Test the camera/video input and frame access independently.
2. Validate CNN inference on the Cortex-A9 using the lightweight test model.
3. Integrate the team's CNN and evaluate its output and latency.
4. Combine the vision result with STM32 sensor information for obstacle decisions.
5. Benchmark the software and identify computational bottlenecks.

The lightweight model is an integration test tool, not evidence of production-level detection accuracy. Additional datasets, repeatable accuracy testing and environmental testing would be required to evaluate robustness.

## 6. Compiler optimization and performance benchmarking

The Cortex-A9 inference workload was initially evaluated without compiler optimization (`-O0`). The original CNN was then rebuilt with GCC `-O3` to improve software execution performance.

In the Vitis/CMake workflow, verify the actual compiler flags in the generated build output. A clean rebuild is important when comparing optimization levels. Do not compare measurements from different models as if they represent the same workload.

### Recorded processing measurements

| Test configuration | Latency |
|---|---:|
| STM32 obstacle detected | 1.322 ms |
| STM32 no echo | 16.128 ms |
| Original CNN, `-O0` | 455.187 ms |
| Combined Zybo, `-O0` | 455.204 ms |
| Original CNN, real-time `-O3` | 60.156 ms |
| B3, `-O3` | 86.952 ms |

For the original CNN comparison:

```text
Speedup = 455.187 / 60.156 = 7.57x
Latency reduction = (455.187 - 60.156) / 455.187 = 86.8%
```

The original CNN is a 64 x 64 binary classifier. B3 uses a different workload (160 x 90, three-class segmentation), so its latency is reported separately rather than treated as a direct compiler speedup comparison.

These measurements describe the recorded processing configurations, not a verified complete sensor-to-motor response time. The improvement is attributed to software compiler optimization of the original CNN; it is not a claim of explicit NEON intrinsics or CNN acceleration in FPGA fabric.

## 7. Cross-platform Git workflow

Linux and Windows are used to evaluate tool compatibility, build configuration, and debugging workflows while sharing the same source repository.

```bash
git status
git branch --show-current
git submodule update --init --recursive
```

The submodule command was useful when setting up the Digilent reference project.

Before working on a clean local branch:

```bash
git pull --rebase origin main
```

After completing and testing changes:

```bash
git add <modified-files>
git commit -m "Describe the verified change"
git push origin main
```

Generated directories such as `build/`, `.gen/`, `.runs/`, `.cache/` and `_ide/` are excluded where appropriate. Source files, reconstruction scripts, project configuration and required dependencies must remain available to recreate the design. Avoid committing machine-specific absolute paths when portable configuration is possible.

When merge conflicts occur, resolve the source conflict, inspect the resulting implementation, and rerun the relevant hardware/software validation before pushing.

## 8. Validation approach and next steps

| Development stage | Status |
|---|---|
| ARM-to-FPGA memory-mapped GPIO test | Validated |
| STM32 sensor/motor control | Implemented |
| UART communication and integration | Implemented |
| Camera/video path and Cortex-A9 CNN testing | Implemented |
| Independent CNN and team model integration | Completed |
| OR-based obstacle decision | Implemented |
| Original CNN compiler optimization | Benchmarked |
| Automated UART logging and regression tests | Future work |
| End-to-end sensor-to-motor latency characterization | Future work |
| MUX-based decision selection and fault handling | Future work |
| Explicit ARM NEON and FPGA CNN acceleration | Future work |

Future validation should include repeatable test cases, serial-data logging, sensor-disconnection scenarios, classification accuracy under different conditions, and separate measurement of inference time and end-to-end response. These are proposed improvements, not completed results.

## 9. Engineering takeaways

The project demonstrates why heterogeneous systems benefit from workload partitioning, independent component testing, careful version control, and measured optimization. Linux provides visibility into the build and debugging process, while cross-platform development encourages reproducible source-based workflows. The central goal is not simply to make individual components work, but to understand how they interact and validate the behavior of the integrated system.
