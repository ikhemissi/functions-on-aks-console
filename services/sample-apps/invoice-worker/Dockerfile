# A Python Function app in a container, as on Kubernetes with KEDA:
# https://learn.microsoft.com/azure/azure-functions/functions-kubernetes-keda
FROM mcr.microsoft.com/azure-functions/python:4-python3.13

ENV AzureWebJobsScriptRoot=/home/site/wwwroot \
    AzureFunctionsJobHost__Logging__Console__IsEnabled=true

COPY requirements.txt /
RUN pip install --no-cache-dir -r /requirements.txt

COPY . /home/site/wwwroot
