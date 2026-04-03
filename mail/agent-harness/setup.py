from setuptools import setup, find_namespace_packages

setup(
    name="cli-anything-mail",
    version="1.0.0",
    description="CLI harness for Apple Mail — control Mail.app from the command line",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    install_requires=[
        "click>=8.0.0",
        "prompt-toolkit>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "cli-anything-mail=cli_anything.mail.mail_cli:main",
        ],
    },
    python_requires=">=3.10",
)
