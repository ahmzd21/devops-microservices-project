pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    triggers { githubPush() }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: false,
                     description: 'Tear everything down after this run')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '5',
               description: 'Time to verify the app and dashboards before teardown')
    }

    environment {
        DOCKERHUB_USER = 'ahmzd21'
        IMAGE_TAG = "${BUILD_NUMBER}"
        NAMESPACE = 'devops-project'
        COMPOSE_PROJECT_NAME = 'devops-ci'
    }

    stages {
        stage('Code Fetch') {
            steps {
                checkout scm
                sh '''
                  rm -rf reports rendered .venv-*
                  echo "Repository : $GIT_URL"
                  echo "Branch     : $GIT_BRANCH"
                  echo "Commit     : $GIT_COMMIT"
                  git log -1 --pretty="Author: %an%nMessage: %s"
                  git status
                '''
            }
        }

        stage('Code Build') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                  set -e
                  for service in frontend product-service order-service; do
                    echo "=== Building $service ==="
                    python -m venv .venv-$service
                    .venv-$service/bin/pip install -q --no-cache-dir -r $service/requirements.txt
                    PYTHONPYCACHEPREFIX=/tmp/pyc .venv-$service/bin/python -m py_compile $service/app.py
                  done
                '''
            }
        }

        stage('Unit Tests') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                  rc=0
                  mkdir -p reports
                  for service in frontend product-service order-service; do
                    echo "=== Testing $service ==="
                    (cd $service && ../.venv-$service/bin/pytest -v -p no:cacheprovider \
                        -o junit_suite_name=$service \
                        --junitxml=../reports/unit-$service.xml) || rc=1
                  done
                  exit $rc
                '''
            }
            post {
                always {
                    junit 'reports/unit-*.xml'
                }
            }
        }

        stage('Build Docker Images') {
            steps {
                sh '''
                  set -e
                  for service in frontend product-service order-service; do
                    docker build -t $DOCKERHUB_USER/$service:$IMAGE_TAG \
                                 -t $DOCKERHUB_USER/$service:latest ./$service
                  done
                  docker images "$DOCKERHUB_USER/*"
                '''
            }
        }

        stage('Push Docker Images') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                    sh '''
                      set -e
                      echo "$DH_TOKEN" | docker login -u "$DH_USER" --password-stdin
                      for service in frontend product-service order-service; do
                        docker push $DOCKERHUB_USER/$service:$IMAGE_TAG
                        docker push $DOCKERHUB_USER/$service:latest
                      done
                      docker logout
                    '''
                }
            }
        }

        stage('Functional Tests') {
            steps {
                sh '''
                  set -e
                  mkdir -p reports
                  export TEST_UID=$(id -u) TEST_GID=$(id -g)
                  docker compose -f docker-compose.test.yml run --rm tests
                '''
            }
            post {
                always {
                    sh 'docker compose -f docker-compose.test.yml --profile test down -v --remove-orphans || true'
                    junit allowEmptyResults: true, testResults: 'reports/functional.xml'
                    archiveArtifacts allowEmptyArchive: true, artifacts: 'reports/**'
                    publishHTML(target: [reportDir: 'reports', reportFiles: 'functional.html',
                        reportName: 'Selenium Report', keepAll: true,
                        alwaysLinkToLastBuild: true, allowMissing: true])
                }
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                sh '''
                  set -e
                  rm -rf rendered && cp -r kubernetes rendered
                  sed -i "s/YOUR_DOCKERHUB_USERNAME/$DOCKERHUB_USER/g; s/IMAGE_TAG/$IMAGE_TAG/g" \
                      rendered/*-deployment.yml

                  kubectl apply -f rendered/namespace.yml
                  for f in mysql-secret mysql-configmap mysql-pv mysql-pvc \
                           mysql-deployment mysql-service; do
                    kubectl apply -f rendered/$f.yml
                  done
                  kubectl rollout status deployment/mysql -n $NAMESPACE --timeout=300s

                  for f in product-service order-service frontend-service \
                           product-deployment order-deployment frontend-deployment hpa; do
                    kubectl apply -f rendered/$f.yml
                  done
                  for d in product-service order-service frontend; do
                    kubectl rollout status deployment/$d -n $NAMESPACE --timeout=240s
                  done

                  if kubectl get crd servicemonitors.monitoring.coreos.com >/dev/null 2>&1; then
                    kubectl apply -f rendered/servicemonitors.yml
                  fi

                  NODE_IP=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
                  curl -fsS --retry 10 --retry-delay 3 --retry-all-errors http://$NODE_IP:30080/ | grep "Mechanical Keyboard"
                  kubectl get deploy,pods,svc,hpa,pvc -n $NAMESPACE -o wide
                '''
            }
        }

        stage('Cleanup') {
            when { expression { return params.RUN_CLEANUP } }
            steps {
                sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
                sh '''
                  # Application resources
                  kubectl delete hpa,deployment,service --all -n $NAMESPACE --ignore-not-found
                  kubectl delete pvc --all -n $NAMESPACE --ignore-not-found
                  kubectl delete pv mysql-pv --ignore-not-found
                  kubectl delete namespace $NAMESPACE --ignore-not-found

                  # Monitoring stack
                  kubectl delete -f kubernetes/servicemonitors.yml --ignore-not-found || true
                  helm uninstall prometheus -n monitoring || true
                  kubectl delete namespace monitoring --ignore-not-found

                  # This application's containers and images only. Never use
                  # "docker rm -f $(docker ps -aq)": it would destroy Minikube.
                  docker compose -f docker-compose.test.yml --profile test down -v --remove-orphans || true
                  docker images "$DOCKERHUB_USER/*" --format '{{.Repository}}:{{.Tag}}' | xargs -r docker rmi -f
                  docker image prune -f
                '''
            }
        }
    }
}
