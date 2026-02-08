import pygame
import sys

# Initialize Pygame
pygame.init()

# Constants
WIDTH, HEIGHT = 800, 600
BALL_SIZE = 20
PADDLE_WIDTH, PADDLE_HEIGHT = 15, 100

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

# Initialize the screen
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption('Pong')

# Ball properties
ball_pos = [WIDTH // 2, HEIGHT // 2]
ball_vel = [5, 5]

# Paddle properties
left_paddle = pygame.Rect(30, HEIGHT // 2 - PADDLE_HEIGHT // 2, PADDLE_WIDTH, PADDLE_HEIGHT)
right_paddle = pygame.Rect(WIDTH - 40, HEIGHT // 2 - PADDLE_HEIGHT // 2, PADDLE_WIDTH, PADDLE_HEIGHT)

# Main game loop
while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    # Move the paddles
    keys = pygame.key.get_pressed()
    if keys[pygame.K_w] and left_paddle.top > 0:
        left_paddle.move_ip(0, -10)
    if keys[pygame.K_s] and left_paddle.bottom < HEIGHT:
        left_paddle.move_ip(0, 10)
    if keys[pygame.K_UP] and right_paddle.top > 0:
        right_paddle.move_ip(0, -10)
    if keys[pygame.K_DOWN] and right_paddle.bottom < HEIGHT:
        right_paddle.move_ip(0, 10)

    # Move the ball
    ball_pos[0] += ball_vel[0]
    ball_pos[1] += ball_vel[1]

    # Ball collision with top and bottom
    if ball_pos[1] <= BALL_SIZE or ball_pos[1] >= HEIGHT - BALL_SIZE:
        ball_vel[1] = -ball_vel[1]

    # Ball collision with paddles
    if left_paddle.collidepoint(ball_pos) or right_paddle.collidepoint(ball_pos):
        ball_vel[0] = -ball_vel[0]

    # Ball reset if it goes out of bounds
    if ball_pos[0] <= 0 or ball_pos[0] >= WIDTH:
        ball_pos = [WIDTH // 2, HEIGHT // 2]

    # Draw everything
    screen.fill(BLACK)
    pygame.draw.ellipse(screen, WHITE, (ball_pos[0] - BALL_SIZE // 2, ball_pos[1] - BALL_SIZE // 2, BALL_SIZE, BALL_SIZE))
    pygame.draw.rect(screen, WHITE, left_paddle)
    pygame.draw.rect(screen, WHITE, right_paddle)
    pygame.display.flip()
    pygame.time.delay(30)