FROM public.ecr.aws/sam/build-python3.10

WORKDIR /layer
RUN mkdir -p python


RUN yum -y install gcc libxml2-devel libxslt-devel zlib-devel openssl-devel \
    libjpeg-turbo-devel freetype-devel lcms2-devel libwebp-devel libpng-devel && yum clean all

RUN pip install --upgrade pip
RUN pip install \
    pillow \
    pdfminer.six \
    fpdf \
    python-docx \
    -t python/

RUN zip -r layer.zip python