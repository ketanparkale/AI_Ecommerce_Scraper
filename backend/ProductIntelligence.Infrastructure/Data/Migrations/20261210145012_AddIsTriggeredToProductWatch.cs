using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ProductIntelligence.Infrastructure.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddIsTriggeredToProductWatch : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "IsTriggered",
                table: "ProductWatches",
                type: "bit",
                nullable: false,
                defaultValue: false);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "IsTriggered",
                table: "ProductWatches");
        }
    }
}
