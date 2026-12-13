# Autonomous Explorer Car

**Embedded Systems | Computer Vision | Hardware/Software Co-Design | System Validation**

A team engineering project exploring how distributed embedded processing can support obstacle detection and collision avoidance in autonomous vehicles and drones. The prototype combines an STM32F103 microcontroller with a Zybo Z7 (Zynq-7000 SoC), camera-based CNN inference, IR sensors, and ultrasonic sensing.

**Project period:** October 2026 - Present  
**Status:** Integrated prototype under testing and optimization (December 2026)  
**Portfolio:** [Engineering portfolio](https://pngo250199.github.io/)

## Highlights

- Integrated STM32 and Zynq-7000 through UART, separating low-level sensing and motor control from higher-level vision processing and decision-making.
- Built a lightweight CNN for independent vision-pipeline testing before validating the team's CNN in the integrated system.
- Measured approximately **7.6x lower processing latency** between the baseline CNN configuration (455.187 ms) and the optimized real-time configuration (60.156 ms).
- Validated Cortex-A9 communication with custom FPGA logic using AXI4-Lite, memory-mapped registers, physical switches, and LEDs.

## 1. Engineering problem

Autonomous systems must interpret sensor and camera inputs and respond quickly to obstacles. Running every task on a single processor can introduce processing bottlenecks and complicate real-time control.

This project investigates a heterogeneous architecture that distributes workloads according to processor capabilities, while measuring latency and validating each subsystem before full integration. It is a safety-system prototype, not a production-ready autonomous vehicle.

## 2. Current system architecture

```mermaid
flowchart LR
    IR[IR sensors] --> MCU[STM32F103 / Cortex-M3]
    US[Ultrasonic sensor] --> MCU
    MCU -->|Sensor status via UART| PS[Zynq-7000 / Cortex-A9]
    CAM[Camera] --> PL[FPGA video pipeline]
    PL --> PS
    PS --> CNN[CNN inference in software]
    CNN --> DEC[Obstacle decision]
    PS -->|Sensor status| DEC
    DEC --> CMD[MOVE / STOP decision]
    MCU --> MOTOR[Motor control / PWM]
```

The diagram shows the functional partitioning and decision path; it does not imply that the CNN is implemented in FPGA fabric or that every physical actuation path has been characterized end to end.

| Component | Responsibility |
| --- | --- |
| STM32F103 / ARM Cortex-M3 | IR and ultrasonic sensing, low-level motor control, sensor-status communication |
| Zybo Z7 / ARM Cortex-A9 | Camera-data processing, CNN inference, UART integration, higher-level decisions |
| Zynq programmable logic (PL) | Camera/video infrastructure and custom AXI peripherals |
| UART | Communication between STM32 and Zybo |
| CNN | Camera-based obstacle classification |

### Current decision logic

The current prototype uses an OR-based obstacle decision rather than a MUX or weighted sensor-fusion algorithm:

```text
STOP = IR_obstacle OR Ultrasonic_obstacle OR CNN_obstacle
MOVE = NOT STOP
```

This is a conceptual representation of the decision behavior, not a claim that these exact variable names appear in the firmware.

## 3. My contributions

- **Integration:** Connected the STM32 and Zybo subsystems via UART and integrated sensor status with the vision-processing path.
- **Component validation:** Developed a small TensorFlow CNN for independent testing, then integrated and validated the team's CNN.
- **Debugging:** Isolated individual hardware/software components, checked interfaces, and resolved integration issues before merging verified functionality.
- **Performance evaluation:** Compared baseline and optimized software configurations and measured processing latency.
- **FPGA bring-up:** Validated memory-mapped communication between the Cortex-A9 and custom FPGA GPIO logic.

## 4. Performance measurements

The following values are from the project processing-latency benchmark.

| Test configuration | Measured latency |
| --- | ---: |
| STM32 - obstacle detected | 1.322 ms |
| STM32 - no echo | 16.128 ms |
| CNN (`-O0`) | 455.187 ms |
| Combined Zybo (`-O0`) | 455.204 ms |
| Real-time configuration (`-O3`) | **60.156 ms** |
| B3 configuration (`-O3`) | 86.952 ms |

Baseline-to-optimized configuration comparison:

```text
Speedup = 455.187 / 60.156 = 7.57x (approximately 7.6x)
Latency reduction = (455.187 - 60.156) / 455.187 x 100 = 86.8%
```

The benchmark identifies the compiler optimization levels as `-O0` and `-O3`. These results compare the recorded configurations; they do not establish an isolated compiler-only speedup, identical workloads across all configurations, or total sensor-to-motor response time. The CNN executes in software on the Cortex-A9. FPGA CNN acceleration and a true NEON-accelerated CNN implementation are not claimed as completed milestones.

## 5. Early milestone: ARM-to-FPGA communication

A custom AXI4-Lite peripheral was packaged in Vivado and connected to the Zynq processing system using AXI SmartConnect.

```text
ARM Cortex-A9 -> AXI4-Lite -> AXI SmartConnect -> Custom FPGA IP -> GPIO
```

The initial register map used base address `0x43C00000`:

| Offset | Address | Function |
| --- | --- | --- |
| `0x00` | `0x43C00000` | Read physical switch inputs |
| `0x04` | `0x43C00004` | Write physical LED outputs |

Example GPIO mapping from the original implementation:

```verilog
input wire [3:0] gpio_in;
output wire [3:0] gpio_out;

assign gpio_out = slv_reg1[3:0];
```

Example bare-metal validation application (initial peripheral configuration):

```c
#include <stdint.h>
#include "xparameters.h"

int main(void)
{
    volatile uint32_t *sw = (volatile uint32_t *)
        (XPAR_CUSTOMIP_0_BASEADDR + 0x00U);
    volatile uint32_t *led = (volatile uint32_t *)
        (XPAR_CUSTOMIP_0_BASEADDR + 0x04U);

    while (1) {
        *led = *sw;
    }
}
```

Writing `0xF` to the LED register successfully illuminated all four LEDs, verifying the software-to-physical-hardware control path. The address and generated base-address macro refer to the initial design and may vary across hardware builds.

## 6. Debugging and engineering lessons

| Issue | Resolution |
| --- | --- |
| Stale custom IP output | Updated the packaged IP, regenerated output products, rebuilt synthesis/implementation, and generated a new bitstream. |
| Vivado `MDRV-1` multiple-driver error | Removed duplicate drivers of `S_AXI_RDATA` introduced during Git conflict resolution. |
| Vision integration | Used a lightweight independent CNN to test the pipeline before validating the team model. |
| High processing latency | Evaluated baseline and optimized software configurations and recorded timing measurements. |

A successful Git merge alone does not establish RTL correctness. Rebuilding and validating the hardware is necessary after integration changes.

## 7. Development environment

- AMD Vivado and Vitis (initial project: 2026.1)
- Verilog RTL, AXI4-Lite, FPGA GPIO, camera/video infrastructure
- Embedded C/C++, GNU Arm toolchain, GCC, CMake
- Python, TensorFlow, CNN testing and benchmark visualization
- STM32F103, Zybo Z7, UART, IR and ultrasonic sensors
- Linux, Windows, Git and GitHub

## 8. Repository organization

| Directory | Area |
| --- | --- |
| [`CNN/`](CNN/) | CNN development and related files |
| [`Pcam_reference_clean/`](Pcam_reference_clean/) | Camera reference design |
| [`STM/workspace/`](STM/workspace/) | STM32 development workspace |
| [`Vitis/`](Vitis/) | Embedded software development |
| [`Vivado/`](Vivado/) | FPGA hardware development |
| [`Screenshots/`](Screenshots/) | Project screenshots |
| [`Technicals/`](Technicals/) | Technical notes and supporting material |
| [`References/`](References/) | Reference material |

The repository supports cross-platform development. Generated build artifacts should be regenerated as needed; the source README identifies Vivado/Vitis build products and bitstreams as files intended to be excluded from version control.

## 9. Project status and future development

| Milestone | Status |
| --- | --- |
| STM32 low-level sensor and motor control | Implemented |
| Cortex-A9 / custom FPGA AXI4-Lite GPIO communication | Validated |
| STM32-to-Zybo UART integration | Implemented |
| Lightweight CNN and team CNN integration testing | Completed |
| OR-based obstacle decision | Implemented |
| Baseline and optimized processing benchmarks | Measured |
| Automated repeatable end-to-end validation | Future work |
| MUX or more advanced sensor decision architecture | Future work |
| NEON/SIMD CNN acceleration | Future work |
| FPGA CNN acceleration | Future work |
| Full autonomous navigation, balancing and advanced control | Future work |

The next objective is to improve repeatable testing, measure complete sensor-to-actuation response, and investigate further software and hardware acceleration without overstating current prototype capabilities.

## Related work

- [FPGA-Accelerated Video Imaging](https://github.com/pngo250199/Hardware-software-co-design-with-FPGAs) - Separate project comparing C, ARM NEON and FPGA Sobel edge detection.
- [Engineering portfolio](https://pngo250199.github.io/) - Project demonstrations, hardware photos and benchmark visuals.

