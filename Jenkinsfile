// Declarative pipeline for the Windows laptop (bat steps).
// Polls GitHub every 2 minutes because the laptop cannot receive webhooks.
pipeline {
    agent any

    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        IMAGE      = 'iot-dashboard:latest'
        CONTAINER  = 'iot-dashboard'
        MQTT_HOST  = '192.168.232.253'
        MQTT_PORT  = '1883'
        PYTHON     = 'C:\Users\Hp\AppData\Local\Programs\Python\Python314\python.exe'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Setup') {
            steps {
                bat '"%PYTHON%" -m venv .ci-venv'
                bat '.ci-venv\Scripts\python.exe -m pip install -q -r requirements.txt'
            }
        }

        stage('Syntax check') {
            steps {
                bat '.ci-venv\Scripts\python.exe -m compileall -q dashboard tools tests'
            }
        }

        stage('Unit tests') {
            steps {
                bat '.ci-venv\Scripts\python.exe -m pytest -v --junitxml=test-results.xml'
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'test-results.xml'
                }
            }
        }

        stage('Docker build') {
            steps {
                bat 'docker build -t %IMAGE% .'
            }
        }

        stage('Deploy') {
            steps {
                // Old container may not exist: ignore errors from stop/rm.
                bat 'docker stop %CONTAINER% || ver > nul'
                bat 'docker rm %CONTAINER% || ver > nul'
                bat 'docker run -d --name %CONTAINER% --restart unless-stopped -p 5000:5000 -e MQTT_HOST=%MQTT_HOST% -e MQTT_PORT=%MQTT_PORT% %IMAGE%'
            }
        }

        stage('Verify') {
            steps {
                retry(10) {
                    sleep time: 3, unit: 'SECONDS'
                    bat 'curl -fsS http://localhost:5000/health'
                }
                bat 'curl -fsS http://localhost:5000/api/status'
            }
        }
    }

    post {
        success { echo 'Dashboard deployed: http://localhost:5000' }
        failure { bat 'docker logs --tail 50 %CONTAINER% || ver > nul' }
    }
}
