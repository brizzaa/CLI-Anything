from setuptools import setup, find_namespace_packages

setup(
    name="cli-anything-spotify",
    version="1.0.0",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    install_requires=[
        "click>=8.0.0",
        "prompt-toolkit>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "cli-anything-spotify=cli_anything.spotify.spotify_cli:main",
        ],
    },
    python_requires=">=3.10",
    description="CLI harness for Spotify on macOS — playback control + AI playlist generation",
    author="cli-anything",
)
