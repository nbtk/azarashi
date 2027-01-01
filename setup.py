import setuptools

VERSION = '1.0.0rc2'
REPOSITORY = 'https://github.com/nbtk/azarashi'

with open('README.md', encoding='utf-8') as f:
    # the page on PyPI stays as it is, so its links go to the documents of this version
    long_description = f.read().replace(f'{REPOSITORY}/blob/main/', f'{REPOSITORY}/blob/v{VERSION}/')

setuptools.setup(
    name='azarashi',
    version=VERSION,
    description='A decoder for emergency alerts from satellites: QZSS DCR, DCX, and Galileo EWSS',
    long_description=long_description,
    long_description_content_type='text/markdown',
    url=REPOSITORY,
    project_urls={
        'Documentation': f'{REPOSITORY}/tree/v{VERSION}/docs',
        'Release Notes': f'{REPOSITORY}/releases',
        'Issues': f'{REPOSITORY}/issues',
    },
    author='nbtk',
    license_expression='MIT',
    classifiers=[
        'Development Status :: 5 - Production/Stable',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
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
