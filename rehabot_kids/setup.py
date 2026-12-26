from setuptools import find_packages, setup

package_name = 'rehabot_kids'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/welcome_test.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Álvaro',
    maintainer_email='alvaro@example.com',
    description='Módulo de contacto inicial, expresión visual y coordinación para Rehabot Kids.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'welcome_node = rehabot_kids.welcome_node:main',
            'expression_node = rehabot_kids.expression_node:main',
        ],
    },
)
