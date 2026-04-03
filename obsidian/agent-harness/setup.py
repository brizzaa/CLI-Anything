from setuptools import setup, find_namespace_packages

setup(
    name="cli-anything-obsidian",
    version="1.0.0",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    install_requires=[
        "click>=8.0.0",
        "prompt-toolkit>=3.0.0",
        "google-generativeai>=0.7.0",
        "pypdf>=4.0.0",
        "python-frontmatter>=1.0.0",
        "trafilatura>=1.6.0",
    ],
    entry_points={
        "console_scripts": [
            "cli-anything-obsidian=cli_anything.obsidian.obsidian_cli:main",
        ],
    },
    python_requires=">=3.10",
    description="CLI harness per Obsidian — gestione vault, note, ricerca e indicizzazione AI",
    author="cli-anything",
)
