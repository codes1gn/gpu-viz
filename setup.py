"""Setup for gpu-viz."""
from setuptools import setup, find_packages

setup(
    name="gpu-viz",
    version="1.0.0",
    author="codes1gn",
    description="GPU kernel visualizer powered by ncu profiling data",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    url="https://github.com/codes1gn/gpu-viz",
    packages=find_packages(exclude=["tests*"]),
    python_requires=">=3.8",
    install_requires=[],
    entry_points={
        "console_scripts": [
            "gv=gpu_viz.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Scientific/Engineering",
        "Topic :: Software Development :: Debuggers",
    ],
)
