import os

if __name__ == '__main__':
    if os.getenv('REDIS_HOST'):
        from .supervisor import main
    else:
        from .service import main
    main()
