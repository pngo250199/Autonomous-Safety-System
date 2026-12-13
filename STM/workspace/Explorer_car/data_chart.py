import matplotlib.pyplot as plt

# Measured latency data in milliseconds
systems = [
    "STM32\nObstacle",
    "STM32\nNo Echo",
    "CNN\n-O0",
    "Combined\n-O0",
    "Real-Time\n-O3",
    "B3\n-O3"
]

latency_ms = [
    1.322,
    16.128,
    455.187,
    455.204,
    60.156,
    86.952
]

# Create chart
plt.figure(figsize=(10, 5))

bars = plt.bar(
    systems,
    latency_ms
)

# Add value above each bar
for bar, value in zip(bars, latency_ms):
    plt.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height() + 6,
        f"{value:.3f} ms",
        ha="center"
    )

plt.title("Autonomous Explorer Car - Processing Latency")
plt.ylabel("Latency (ms)")
plt.xlabel("Test Configuration")

plt.grid(
    axis="y",
    linestyle="--",
    alpha=0.5
)

plt.tight_layout()

# Save image for report/presentation
plt.savefig(
    "latency_comparison.png",
    dpi=300
)

plt.show()
