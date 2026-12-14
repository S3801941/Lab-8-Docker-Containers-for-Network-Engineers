# This docker file will set up the environment for the Lab 8 Docker Containers for Network Engineers project
# It will install all necessary dependencies and configure the environment accordingly.
# The first thing I will configure with it is the python 3.11 base. This will ensure that the environment has the correct version of Python installed.
# Next I will install the systems dependencies required for Ansible and SSH. This would include things like openssh-client, sshpass, and git.
# I will also pip install the dependencies inside the requirements.txt file to ensure that all Python dependencies are installed correctly.
# On top of that  will copy the src/, playbooks/, inventories/, requirements.yml, and logs/ scaffold into /app.
# I will have the docker file run ansible-galaxy collection install -r requirements.yml to ensure all required Ansible collections are installed at build time.
# I will also create a non-root user to run the container for security purposes which sets the workdir in the /app directory.
# I will also expose port 8000 for the application to be accessible externally and I will have a HEALTHCHECK configured which will go to the /health endpoint to ensure the application is running correctly.
# Finally, I will have the CMD be "uicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8000" to start the application and have it logg DOCKERFILE_OK once everything is up and running.

# Set the base image to Python 3.11 slim version
FROM python:3.11-slim

# Install system dependencies required for Ansible and SSH
# Keep the base image's current security updates; pinning needs a Debian apt snapshot.
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    openssh-client \
    sshpass \
    git \
    && rm -rf /var/lib/apt/lists/*

# Set the working directory to /app
WORKDIR /app

# Copy the application files into the container
COPY src/ playbooks/ inventories/ requirements.txt requirements.yml logs/ /app/

# Install dependencies and create a non-root user to run the container
RUN pip install --no-cache-dir -r requirements.txt \
    && ansible-galaxy collection install -r requirements.yml \
    && useradd --uid 1000 --user-group --create-home appuser

# Log a message indicating that the Dockerfile build was successful
RUN echo "DOCKERFILE_OK" > logs/lab8.log

# Switch to the non-root user for running the application
USER 1000:1000

# Expose port 8000 for the application
EXPOSE 8000

# Configure a health check for the application
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD ["curl", "-f", "http://localhost:8000/health"]

# Set the default command to start the application
CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8000"]
