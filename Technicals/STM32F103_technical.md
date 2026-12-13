# STM32F103 Safety Controller

Bare-metal firmware for the **Autonomous Explorer Car**, developed on the STM32F103C8T6 (ARM Cortex-M3). The controller handles short-range obstacle sensing, low-level motor actuation, and UART communication with the Zybo Z7 (Zynq-7000) processing platform.

## 1. Engineering Objective

Autonomous vehicles need timely obstacle sensing and motor response while higher-level perception processes camera data. This prototype separates those workloads across two processors:

- **STM32:** IR and ultrasonic sensing, PWM motor control, and sensor-status communication.
- **Zybo Z7:** camera processing, software CNN inference, and higher-level obstacle decisions.

The STM32 firmware was developed and tested independently before integration. The firmware is now implemented and flashed; further system development is focused on the Zybo side.

## 2. System Architecture

```mermaid
flowchart LR
    IR[IR obstacle sensor] --> MCU[STM32F103 / Cortex-M3]
    US[HC-SR04 ultrasonic sensor] --> MCU
    MCU <-->|UART| ZYBO[Zybo Z7 / Cortex-A9]
    CAM[Camera] --> ZYBO
    MCU -->|PWM and direction GPIO| DRIVER[L298N motor driver]
    DRIVER --> MOTOR[DC motor]
```

The diagram represents the functional system partitioning. The project is a laboratory safety prototype, not a certified safety controller or production-ready autonomous vehicle.

## 3. Development Environment

| Component | Tool or platform |
| --- | --- |
| Microcontroller | STM32F103C8T6 Blue Pill |
| Processor | ARM Cortex-M3 |
| Programming | Bare-metal C, CMSIS, direct register access |
| Device support | STM32CubeF1 |
| Compiler | GNU Arm Embedded Toolchain (`arm-none-eabi-gcc`) |
| Build system | CMake and Unix Makefiles |
| Editor | VS Code |
| Serial validation | USB-to-UART adapter and Linux terminal |

The project uses CMSIS device definitions rather than relying on STM32 HAL for peripheral configuration. This exposes RCC, GPIO, USART and timer registers directly and provides visibility into hardware configuration.

## 4. Hardware Interfaces

| Peripheral | Signal | STM32 pin | Purpose |
| --- | --- | --- | --- |
| USART2 | TX | PA2 | Transmit sensor/status data |
| USART2 | RX | PA3 | Receive data from the external processor |
| IR sensor | OUT | PB0 | Active-low obstacle input |
| HC-SR04 | TRIG | PB1 | Trigger ultrasonic measurement |
| HC-SR04 | ECHO | PB10 | Receive echo pulse through voltage divider |
| L298N | IN1 | PB11 | Motor direction control |
| L298N | IN2 | PB12 | Motor direction control |
| L298N | ENA | PA6 (TIM3_CH1) | PWM motor speed/enable control |

The HC-SR04 ECHO signal is reduced from its 5 V level using a voltage divider before entering the STM32 input. The controller, sensors, and connected communication devices require an appropriate common ground. The motor driver uses an appropriate motor supply rather than powering the motor from a microcontroller GPIO pin.

## 5. Project Structure

The original CMake-based firmware source layout is:

```text
Explorer_car/
├── CMakeLists.txt
├── cubeide-gcc.cmake
├── STM32F103C8TX_FLASH.ld
├── Startup/
│   └── startup_stm32f103c8tx.s
├── Sources/
│   ├── main.c
│   └── Firmwares_sources/
│       └── uart.c
├── Inc/
│   └── Firmwares_headers/
│       └── uart.h
└── stm32cubef1/
    └── STM32Cube_FW_F1_V1.8.0/
```

This is the original directory structure, not an exhaustive listing of the final sensor and motor driver files. Refer to the current source tree for the full implementation.

## 6. Build Configuration

The firmware build includes the Cortex-M3 compiler configuration, STM32 linker script, startup assembly, CMSIS core headers, and the STM32F1 device headers. The `STM32F103xB` compile definition selects the correct device header.

```text
Application C code
        ↓
CMSIS / stm32f1xx.h
        ↓ STM32F103xB
stm32f103xb.h
        ↓
Memory-mapped peripheral registers
        ↓
RCC / GPIO / USART / TIM
```

From the firmware project directory, configure:

```bash
cmake \
  -DCMAKE_TOOLCHAIN_FILE=cubeide-gcc.cmake \
  -S . \
  -B Debug \
  -G "Unix Makefiles" \
  -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```

Build:

```bash
cmake --build Debug
```

The generated firmware is placed under `Debug/`. The generated `compile_commands.json` also supports VS Code IntelliSense. The exact executable name is determined by the current CMake target.

## 7. Bare-Metal GPIO Configuration

Each STM32F103 GPIO pin has a four-bit configuration field in one of two control registers:

```text
GPIOx_CRL: pins 0–7
GPIOx_CRH: pins 8–15
Configuration field: CNF[1:0] MODE[1:0]
```

The starting bit position is `pin * 4` for CRL and `(pin - 8) * 4` for CRH.

### Ultrasonic trigger: PB1

After enabling the GPIOB peripheral clock, PB1 can be configured as a 2 MHz general-purpose push-pull output:

```c
GPIOB->CRL &= ~(0xFU << 4);
GPIOB->CRL |=  (0x2U << 4);
```

The first operation clears the existing four-bit field. The second writes `0010` to select the output mode.

### Ultrasonic echo: PB10

PB10 is in CRH at bit position `(10 - 8) * 4 = 8`:

```c
GPIOB->CRH &= ~(0xFU << 8);
GPIOB->CRH |=  (0x4U << 8);
```

`0100` selects a floating digital input. The ECHO signal is connected through the voltage divider described above.

### GPIO input and output

Unlike the configuration registers, GPIO data registers use one bit per pin:

```c
GPIOB->BSRR = (1U << 1);  /* Set PB1 high */
GPIOB->BRR  = (1U << 1);  /* Set PB1 low */
```

Read the echo input:

```c
if (GPIOB->IDR & (1U << 10))
{
    /* Echo input is high. */
}
```

Read the active-low IR sensor:

```c
if (!(GPIOB->IDR & (1U << 0)))
{
    /* IR obstacle detected. */
}
```

These are explanatory register-level snippets, not a complete initialization routine.

| Register type | Bits per pin | Bit position or mask |
| --- | ---: | --- |
| CRL | 4 | `pin * 4` |
| CRH | 4 | `(pin - 8) * 4` |
| IDR / ODR / BSRR / BRR (pin set/reset mask) | 1 | `1U << pin` |

## 8. Sensor and Motor Control

### Ultrasonic ranging

The HC-SR04 is used for short-range distance measurements. The documented implementation uses TIM2 with a microsecond time base to measure the echo pulse duration.

```text
Trigger pulse (10 us)
        ↓
Wait for ECHO
        ↓
Measure ECHO high duration
        ↓
Calculate distance
```

Approximate conversion:

```text
distance_cm = echo_time_us / 58
```

A no-echo condition is handled separately from a valid distance measurement. No echo alone is not proof that the path is clear.

### IR obstacle sensing

The IR module provides a digital obstacle signal. Its physical output is active-low: PB0 reads zero when an obstacle is detected. The firmware can normalize this raw input into an obstacle-status flag before combining or transmitting sensor information.

### Motor actuation

The STM32 controls the L298N using direction GPIOs (PB11/PB12) and the TIM3 channel 1 PWM output on PA6. This separates low-level actuation from camera inference and higher-level processing on the Zybo.

## 9. UART Communication and Integration

USART2 transmission and reception were independently validated using a USB-to-UART adapter before STM32-to-Zybo integration.

```text
STM32 sensor acquisition
        ↓
USART2 TX / RX
        ↕
Zybo Cortex-A9
        ↓
Sensor and CNN obstacle decision
        ↓
MOVE / STOP command path
        ↓
STM32 motor control
```

Linux serial inspection was used during development, for example:

```bash
ls /dev/ttyUSB*
picocom -b 115200 /dev/ttyUSB0
```

The example is for the PC diagnostic serial connection; use the baud rate and device matching the current firmware or test setup. The exact integrated packet format, timeout handling, and command encoding should be checked against the final UART source rather than inferred from an earlier development protocol.

The integrated project's higher-level decision is conceptually OR-based:

```text
STOP = IR_obstacle OR Ultrasonic_obstacle OR CNN_obstacle
MOVE = NOT STOP
```

The CNN runs on the Zybo Cortex-A9, not the STM32. This equation describes the integrated decision logic, not necessarily the literal STM32 implementation. Communication-loss and fail-safe behavior require separate validation before safety-critical use.

## 10. Validation and Performance

Subsystems were tested independently before system integration:

| Test | Status |
| --- | --- |
| Cortex-M3 CMake build and initial firmware execution | Completed |
| USART2 TX (PA2) and RX (PA3) | Physically validated |
| IR obstacle input (PB0) | Physically validated |
| Ultrasonic trigger, echo timing and distance calculation | Physically validated |
| Combined IR and ultrasonic sensing | Validated |
| L298N direction and PWM motor-control implementation | Implemented |
| STM32-to-Zybo UART integration | Implemented |
| Full sensor-to-motor latency and fault-injection testing | Not yet characterized |

### Measured STM32 processing latency

| Test configuration | Measured latency |
| --- | ---: |
| Obstacle detected | **1.322 ms** |
| No echo | **16.128 ms** |

These are the reported STM32 processing measurements from the project benchmark. The no-echo case takes longer because the ranging operation waits for a response or timeout. The measurements do not establish worst-case response guarantees or complete sensor-to-actuator latency.

The main project README also documents Zybo CNN processing benchmarks, including the baseline and optimized configurations. Those CNN measurements are separate from the STM32 measurements.

## 11. Current Status and Future Work

The STM32 firmware has progressed beyond its initial toolchain and USART bring-up. Sensor acquisition, motor-control implementation, and UART integration are complete for the current prototype. The current firmware is flashed and maintained as the integration baseline.

Future **system-level** development includes:

- Repeatable end-to-end sensor-to-actuation measurements.
- Communication timeout, invalid-data, and sensor fault-injection testing.
- System-level automated validation.
- Further Zybo-side CNN and image-processing optimization.

These are future validation objectives, not claims of implemented safety guarantees or a request to modify the finalized STM32 firmware.

## Engineering Takeaways

This subsystem demonstrates bare-metal embedded C, CMSIS register-level programming, GPIO and timer configuration, UART bring-up, sensor interfacing, PWM motor actuation, and incremental hardware/software validation. Partitioning low-level control from higher-level vision processing allows each processor's workload to be developed and measured independently.

[Return to the main Autonomous Safety System Project](https://github.com/pngo250199/zybo_with_cnn)
