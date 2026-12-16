from setuptools import setup, find_packages

setup(
    name="Magia RPG",
    version="0.1.0",
    description="Descripción del proyecto",
    author="Tu Nombre",
    author_email="tu@email.com",
    packages=find_packages(),
    install_requires=[
        # Dependencias
    ],
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "Magia RPG=src.main:main",
        ],
    },
)
