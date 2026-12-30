import setuptools

with open('README.md', encoding='utf-8') as f:
    long_description = f.read()

setuptools.setup(
    name='azarashi',
    version='0.17.1',
    description='A decoder for emergency alerts from satellites: QZSS DC Report (DCR, DCX) and Galileo EWSS',
    long_description=long_description,
    long_description_content_type='text/markdown',
    url='https://github.com/nbtk/azarashi',
    author='nbtk',
    license='MIT',
    classifiers=[
        'Development Status :: 5 - Production/Stable',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
        'License :: OSI Approved :: MIT License',
        'Typing :: Typed',
    ],
    packages=setuptools.find_packages(),
    package_data={'azarashi': ['py.typed'], 'azarashi.json': ['schemas/*.json']},
    install_requires=['pyserial>=3.5'],
    python_requires='>=3.11',
    entry_points={
        'console_scripts': [
            'azarashi=azarashi.__main__:main',
        ],
    },
)
