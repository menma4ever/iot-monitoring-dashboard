pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
    }

    triggers {
        pollSCM('* * * * *')
    }

    environment {
        IMAGE_NAME = 'iot-monitoring-dashboard'
        CONTAINER_NAME = 'iot-dashboard'
    }

    stages {

        stage('Retrieve Application from GitHub') {
            steps {
                checkout scm
            }
        }

        stage('Validate Python Syntax') {
            steps {
                bat 'docker run --rm -v "%WORKSPACE%:/app:ro" -w /app python:3.12-slim sh -c "PYTHONPYCACHEPREFIX=/tmp/pycache python -m py_compile app.py sensors.py test_sensors.py calculator.py test_calculator.py"'
            }
        }

        stage('Calculator Tests') {
            steps {
                bat 'docker run --rm -v "%WORKSPACE%:/app:ro" -w /app python:3.12-slim sh -c "pip install --no-cache-dir pytest && python -m pytest -v -p no:cacheprovider test_calculator.py"'
            }
        }

        stage('Execute Automated Tests') {
            steps {
                bat 'docker run --rm -v "%WORKSPACE%:/app:ro" -w /app python:3.12-slim sh -c "pip install --no-cache-dir pytest -r requirements.txt && python -m pytest -v -p no:cacheprovider && python -c \'from app import app; assert app.test_client().get(chr(47)).status_code == 200\'"'
            }
        }

        stage('Build Docker Image') {
            steps {
                bat 'docker build -t %IMAGE_NAME%:%BUILD_NUMBER% .'
            }
        }

        stage('Deploy Application') {
            steps {
                bat '''
                    docker rm -f %CONTAINER_NAME%
                    docker run -d --name %CONTAINER_NAME% -p 127.0.0.1:5000:5000 %IMAGE_NAME%:%BUILD_NUMBER%
                '''
            }
        }

        stage('Verify Application Availability') {
            steps {
                bat 'curl --fail --retry 10 --retry-delay 2 --retry-all-errors --connect-timeout 5 --max-time 10 http://127.0.0.1:5000/'
            }
        }
    }

    post {
        success {
            echo 'Application deployed successfully.'
        }

        failure {
            echo 'Pipeline failed. Check console output.'
            bat '''
                docker ps -a --filter name=%CONTAINER_NAME%
                docker logs --tail 50 %CONTAINER_NAME%
                exit /b 0
            '''
        }
    }
}
